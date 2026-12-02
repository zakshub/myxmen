"""Decisions, Human Approvals, Risks, Artifacts, Quality Gates, Verifications, Releases, and Handover."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from myxmen.db.connection import row_to_dict, rows_to_dicts, transaction
from myxmen.domain.constants import (
    DECISION_CLASSES,
    DEFECT_SEVERITIES,
    RISK_CATEGORIES,
    RISK_LEVELS,
    RISK_STATUSES,
    SENSITIVITY_LEVELS,
    VERIFICATION_CATEGORIES,
    VERIFICATION_OUTCOMES,
)
from myxmen.domain.governance import (
    ActorContext,
    enforce_decision_authority,
    enforce_independent_reviewer,
    enforce_project_not_halted,
    evaluate_release_blockers,
    require_commander_or_owner,
    require_owner,
)
from myxmen.errors import GovernanceBlockedError, NotFoundError, ValidationError
from myxmen.services.audit_service import record_audit, sha256_text, utc_now
from myxmen.services.org_service import get_role_by_id
from myxmen.services.project_service import get_project
from myxmen.services.work_service import get_work_item


# --- Artifacts & Evidence ---

def list_artifacts(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    return rows_to_dicts(
        conn.execute(
            """
            SELECT a.*, r.display_name AS author_role_name, w.code AS work_item_code
            FROM artifacts a
            LEFT JOIN roles r ON r.id = a.author_role_id
            LEFT JOIN work_items w ON w.id = a.work_item_id
            WHERE a.project_id = ?
            ORDER BY a.id DESC
            """,
            (project_id,),
        ).fetchall()
    )


def create_artifact(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    actor: ActorContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    project = get_project(conn, project_id)
    enforce_project_not_halted(project["operational_control"], "record artifact")

    title = str(payload.get("title", "")).strip()
    artifact_type = str(payload.get("artifact_type", "document")).strip()
    content = str(payload.get("content", ""))
    location = str(payload.get("location_or_uri", "")).strip()
    sensitivity = str(payload.get("sensitivity", "internal")).strip().lower()
    if not title:
        raise ValidationError("Artifact title is required.")
    if not content.strip() and not location:
        raise ValidationError("Provide artifact content or a source location/URI.")
    if sensitivity not in SENSITIVITY_LEVELS:
        raise ValidationError(f"Invalid sensitivity '{sensitivity}'.")

    work_item_id = payload.get("work_item_id")
    work_item_id = int(work_item_id) if work_item_id not in (None, "") else None
    specialist_run_id = payload.get("specialist_run_id")
    specialist_run_id = int(specialist_run_id) if specialist_run_id not in (None, "") else None
    author_role_id = payload.get("author_role_id")
    author_role_id = int(author_role_id) if author_role_id not in (None, "") else None
    author_name = str(payload.get("author_name", actor.actor_name)).strip() or actor.actor_name

    # Auto-increment version if an artifact with same title exists on project
    prev = conn.execute(
        "SELECT MAX(version) AS mv FROM artifacts WHERE project_id = ? AND title = ?",
        (project_id, title),
    ).fetchone()
    version = int(prev["mv"] or 0) + 1
    digest = sha256_text(content if content else location)
    now = utc_now()

    with transaction(conn):
        cur = conn.execute(
            """
            INSERT INTO artifacts (
                project_id, work_item_id, specialist_run_id, title, artifact_type,
                version, location_or_uri, content, content_sha256, author_role_id,
                author_name, verification_status, sensitivity, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'unverified', ?, ?)
            """,
            (
                project_id,
                work_item_id,
                specialist_run_id,
                title,
                artifact_type,
                version,
                location,
                content,
                digest,
                author_role_id,
                author_name,
                sensitivity,
                now,
            ),
        )
        aid = int(cur.lastrowid)
        record_audit(
            conn,
            actor=actor,
            entity_type="artifact",
            entity_id=aid,
            project_id=project_id,
            action="create_artifact",
            reason=f"Recorded artifact '{title}' v{version}",
            details={"version": version, "sha256": digest[:16], "work_item_id": work_item_id},
        )
    return dict(conn.execute("SELECT * FROM artifacts WHERE id = ?", (aid,)).fetchone())


# --- Decision Register (Append-Oriented) ---

def list_decisions(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    items = rows_to_dicts(
        conn.execute(
            "SELECT * FROM decisions WHERE project_id = ? ORDER BY id DESC",
            (project_id,),
        ).fetchall()
    )
    for item in items:
        try:
            item["options"] = json.loads(item["options_json"])
        except json.JSONDecodeError:
            item["options"] = []
    return items


def create_decision(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    actor: ActorContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    project = get_project(conn, project_id)
    enforce_project_not_halted(project["operational_control"], "record decision")

    decision_class = str(payload.get("decision_class", "routine_task_sequencing")).strip()
    if decision_class not in DECISION_CLASSES:
        raise ValidationError(f"Unknown decision_class '{decision_class}'.")
    required_tier = DECISION_CLASSES[decision_class]

    statement = str(payload.get("statement", "")).strip()
    context = str(payload.get("context", "")).strip()
    if not statement or not context:
        raise ValidationError("Decision statement and context are required (docs/09 §4).")

    options = payload.get("options", [])
    if isinstance(options, str):
        options = [o.strip() for o in options.splitlines() if o.strip()]
    options_json = json.dumps(options, ensure_ascii=False)

    supersedes_id = payload.get("supersedes_decision_id")
    supersedes_id = int(supersedes_id) if supersedes_id not in (None, "") else None

    count = conn.execute(
        "SELECT COUNT(*) AS c FROM decisions WHERE project_id = ?", (project_id,)
    ).fetchone()["c"]
    code = str(payload.get("code", "")).strip() or f"DEC-{count + 1:03d}"

    requested_status = str(payload.get("status", "proposed")).strip().lower()
    if requested_status not in {"proposed", "approved", "rejected", "deferred"}:
        raise ValidationError(f"Invalid initial decision status '{requested_status}'.")
    if requested_status in {"approved", "rejected"}:
        enforce_decision_authority(actor, decision_class)

    now = utc_now()
    with transaction(conn):
        if supersedes_id is not None:
            old = conn.execute("SELECT id, code FROM decisions WHERE id = ? AND project_id = ?", (supersedes_id, project_id)).fetchone()
            if not old:
                raise NotFoundError(f"Superseded decision #{supersedes_id} not found on this project.")
            conn.execute("UPDATE decisions SET status = 'superseded' WHERE id = ?", (supersedes_id,))

        cur = conn.execute(
            """
            INSERT INTO decisions (
                project_id, code, decision_class, statement, context, options_json,
                recommendation, decision_owner, required_tier, status, rationale,
                affected_items, revisit_trigger, supersedes_decision_id,
                decided_by, decided_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                code,
                decision_class,
                statement,
                context,
                options_json,
                str(payload.get("recommendation", "")).strip(),
                str(payload.get("decision_owner", "Zak" if required_tier == "OWNER" else "Sirfaraz")).strip(),
                required_tier,
                requested_status,
                str(payload.get("rationale", "")).strip(),
                str(payload.get("affected_items", "")).strip(),
                str(payload.get("revisit_trigger", "")).strip(),
                supersedes_id,
                actor.actor_name if requested_status in {"approved", "rejected"} else "",
                now if requested_status in {"approved", "rejected"} else None,
                now,
            ),
        )
        did = int(cur.lastrowid)
        record_audit(
            conn,
            actor=actor,
            entity_type="decision",
            entity_id=did,
            project_id=project_id,
            action="create_decision",
            reason=f"Recorded {code} ({decision_class}) as {requested_status}",
            details={"code": code, "required_tier": required_tier, "supersedes": supersedes_id},
        )
    row = dict(conn.execute("SELECT * FROM decisions WHERE id = ?", (did,)).fetchone())
    row["options"] = json.loads(row["options_json"])
    return row


def decide_decision(
    conn: sqlite3.Connection,
    *,
    decision_id: int,
    actor: ActorContext,
    status: str,
    rationale: str,
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM decisions WHERE id = ?", (decision_id,)).fetchone()
    if not row:
        raise NotFoundError(f"Decision #{decision_id} not found.")
    dec = dict(row)
    if status not in {"approved", "rejected", "deferred"}:
        raise ValidationError("Decision resolution status must be approved, rejected, or deferred.")
    if not rationale or not rationale.strip():
        raise ValidationError("Decision rationale is mandatory for auditability (docs/03 §9).")

    enforce_decision_authority(actor, dec["decision_class"])
    now = utc_now()
    with transaction(conn):
        conn.execute(
            """
            UPDATE decisions
            SET status = ?, rationale = ?, decided_by = ?, decided_at = ?
            WHERE id = ?
            """,
            (status, rationale.strip(), actor.actor_name, now, decision_id),
        )
        record_audit(
            conn,
            actor=actor,
            entity_type="decision",
            entity_id=decision_id,
            project_id=dec["project_id"],
            action=f"decision_{status}",
            reason=rationale.strip(),
            details={"code": dec["code"], "decision_class": dec["decision_class"]},
        )
    out = dict(conn.execute("SELECT * FROM decisions WHERE id = ?", (decision_id,)).fetchone())
    out["options"] = json.loads(out["options_json"])
    return out


# --- Human Approval Queue (8-Point Brief per docs/07 §5) ---

def list_approvals(
    conn: sqlite3.Connection,
    *,
    project_id: int | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    sql = """
        SELECT a.*, p.code AS project_code, p.title AS project_title
        FROM approvals a
        JOIN projects p ON p.id = a.project_id
        WHERE 1=1
    """
    params: list[Any] = []
    if project_id is not None:
        sql += " AND a.project_id = ?"
        params.append(project_id)
    if status:
        sql += " AND a.status = ?"
        params.append(status)
    sql += " ORDER BY CASE a.status WHEN 'pending' THEN 0 ELSE 1 END, a.id DESC"
    return rows_to_dicts(conn.execute(sql, params).fetchall())


def create_approval_request(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    actor: ActorContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    project = get_project(conn, project_id)
    enforce_project_not_halted(project["operational_control"], "request approval")

    required_fields = [
        "title",
        "what_is_needed",
        "why_now",
        "options_summary",
        "tradeoffs",
        "supporting_evidence",
        "delay_impact",
        "option_risks",
        "exact_authorization",
    ]
    missing = [f for f in required_fields if not str(payload.get(f, "")).strip()]
    if missing:
        raise ValidationError(
            f"Approval request must be decision-ready (docs/07 §5). Missing fields: {', '.join(missing)}."
        )

    approval_type = str(payload.get("approval_type", "project_baseline")).strip()
    required_tier = str(payload.get("required_tier", "OWNER")).strip().upper()
    if required_tier not in {"OWNER", "COMMANDER"}:
        raise ValidationError("required_tier must be OWNER or COMMANDER.")

    decision_id = payload.get("decision_id")
    decision_id = int(decision_id) if decision_id not in (None, "") else None
    work_item_id = payload.get("work_item_id")
    work_item_id = int(work_item_id) if work_item_id not in (None, "") else None
    now = utc_now()

    with transaction(conn):
        cur = conn.execute(
            """
            INSERT INTO approvals (
                project_id, decision_id, work_item_id, approval_type, title,
                what_is_needed, why_now, options_summary, tradeoffs,
                supporting_evidence, delay_impact, option_risks, exact_authorization,
                required_tier, status, requested_by, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)
            """,
            (
                project_id,
                decision_id,
                work_item_id,
                approval_type,
                str(payload["title"]).strip(),
                str(payload["what_is_needed"]).strip(),
                str(payload["why_now"]).strip(),
                str(payload["options_summary"]).strip(),
                str(payload["tradeoffs"]).strip(),
                str(payload["supporting_evidence"]).strip(),
                str(payload["delay_impact"]).strip(),
                str(payload["option_risks"]).strip(),
                str(payload["exact_authorization"]).strip(),
                required_tier,
                actor.actor_name,
                now,
            ),
        )
        aid = int(cur.lastrowid)
        conn.execute(
            """
            INSERT INTO inbox_messages (
                project_id, adapter_name, direction, sender, recipient, subject, body, created_at
            ) VALUES (?, 'local_inbox', 'outbound_briefing', ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                actor.actor_name,
                "Zak" if required_tier == "OWNER" else "Sirfaraz",
                f"Approval Needed [{project['code']}]: {payload['title']}",
                f"Decision needed: {payload['what_is_needed']}\nExact authorization: {payload['exact_authorization']}",
                now,
            ),
        )
        record_audit(
            conn,
            actor=actor,
            entity_type="approval",
            entity_id=aid,
            project_id=project_id,
            action="create_approval_request",
            reason=f"Requested {required_tier} approval: {payload['title']}",
            details={"approval_type": approval_type, "required_tier": required_tier},
        )
    return dict(conn.execute("SELECT * FROM approvals WHERE id = ?", (aid,)).fetchone())


def resolve_approval(
    conn: sqlite3.Connection,
    *,
    approval_id: int,
    actor: ActorContext,
    action: str,
    notes: str,
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM approvals WHERE id = ?", (approval_id,)).fetchone()
    if not row:
        raise NotFoundError(f"Approval #{approval_id} not found.")
    appr = dict(row)

    status_map = {
        "approve": "approved",
        "approved": "approved",
        "reject": "rejected",
        "rejected": "rejected",
        "request_clarification": "clarification_requested",
        "clarification_requested": "clarification_requested",
    }
    new_status = status_map.get(action.strip().lower())
    if not new_status:
        raise ValidationError("action must be approve, reject, or request_clarification.")
    if not notes or not notes.strip():
        raise ValidationError("Resolution notes are required for auditability.")

    if appr["required_tier"] == "OWNER":
        require_owner(actor, f"{new_status} approval '{appr['title']}'")
    else:
        require_commander_or_owner(actor, f"{new_status} approval '{appr['title']}'")

    now = utc_now()
    with transaction(conn):
        conn.execute(
            """
            UPDATE approvals
            SET status = ?, resolved_by = ?, resolution_notes = ?, resolved_at = ?
            WHERE id = ?
            """,
            (new_status, actor.actor_name, notes.strip(), now, approval_id),
        )
        if appr["decision_id"] and new_status in {"approved", "rejected"}:
            conn.execute(
                "UPDATE decisions SET status = ?, rationale = ?, decided_by = ?, decided_at = ? WHERE id = ?",
                (new_status, notes.strip(), actor.actor_name, now, appr["decision_id"]),
            )
        record_audit(
            conn,
            actor=actor,
            entity_type="approval",
            entity_id=approval_id,
            project_id=appr["project_id"],
            action=f"approval_{new_status}",
            reason=notes.strip(),
            details={"approval_type": appr["approval_type"], "title": appr["title"]},
        )
    return dict(conn.execute("SELECT * FROM approvals WHERE id = ?", (approval_id,)).fetchone())


# --- Risk Register (11 Fields per docs/08 §5) ---

def list_risks(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    return rows_to_dicts(
        conn.execute(
            """
            SELECT r.*, ro.display_name AS owner_role_name, ro.marvel_identity AS owner_marvel
            FROM risks r
            JOIN roles ro ON ro.id = r.owner_role_id
            WHERE r.project_id = ?
            ORDER BY
                CASE r.impact WHEN 'critical' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END,
                r.id DESC
            """,
            (project_id,),
        ).fetchall()
    )


def create_risk(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    actor: ActorContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    project = get_project(conn, project_id)
    enforce_project_not_halted(project["operational_control"], "register risk")

    description = str(payload.get("description", "")).strip()
    category = str(payload.get("category", "technical_operational")).strip().lower()
    likelihood = str(payload.get("likelihood", "medium")).strip().lower()
    impact = str(payload.get("impact", "medium")).strip().lower()
    mitigation = str(payload.get("mitigation", "")).strip()
    owner_role_id = payload.get("owner_role_id")

    if not description or not mitigation or owner_role_id in (None, ""):
        raise ValidationError("description, mitigation, and owner_role_id are required (docs/08 §5).")
    if category not in RISK_CATEGORIES:
        raise ValidationError(f"Invalid risk category '{category}'.")
    if likelihood not in RISK_LEVELS or impact not in RISK_LEVELS:
        raise ValidationError("likelihood and impact must be critical, high, medium, or low.")
    owner_role_id = int(owner_role_id)
    get_role_by_id(conn, owner_role_id)

    count = conn.execute(
        "SELECT COUNT(*) AS c FROM risks WHERE project_id = ?", (project_id,)
    ).fetchone()["c"]
    code = str(payload.get("code", "")).strip() or f"RSK-{count + 1:03d}"
    now = utc_now()

    with transaction(conn):
        cur = conn.execute(
            """
            INSERT INTO risks (
                project_id, code, description, category, likelihood, impact,
                evidence_uncertainty, mitigation, contingency, owner_role_id,
                escalation_requirement, acceptance_authority, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?, ?)
            """,
            (
                project_id,
                code,
                description,
                category,
                likelihood,
                impact,
                str(payload.get("evidence_uncertainty", "")).strip(),
                mitigation,
                str(payload.get("contingency", "")).strip(),
                owner_role_id,
                str(payload.get("escalation_requirement", "Escalate to Sirfaraz; escalate high/critical to Zak.")).strip(),
                str(payload.get("acceptance_authority", "Zak" if impact in {"high", "critical"} else "Sirfaraz")).strip(),
                now,
                now,
            ),
        )
        rid = int(cur.lastrowid)
        record_audit(
            conn,
            actor=actor,
            entity_type="risk",
            entity_id=rid,
            project_id=project_id,
            action="create_risk",
            reason=f"Registered {code} ({category}, {likelihood}/{impact})",
            details={"code": code, "category": category, "impact": impact},
        )
    return dict(conn.execute("SELECT * FROM risks WHERE id = ?", (rid,)).fetchone())


def update_risk_status(
    conn: sqlite3.Connection,
    *,
    risk_id: int,
    actor: ActorContext,
    status: str,
    reason: str,
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM risks WHERE id = ?", (risk_id,)).fetchone()
    if not row:
        raise NotFoundError(f"Risk #{risk_id} not found.")
    risk = dict(row)
    if status not in RISK_STATUSES:
        raise ValidationError(f"status must be one of {RISK_STATUSES}.")
    if not reason or not reason.strip():
        raise ValidationError("Risk status update requires an explicit reason.")
    # High/critical risk acceptance is Zak-reserved (docs/03 §2)
    if status == "accepted" and risk["impact"] in {"high", "critical"}:
        require_owner(actor, f"accept {risk['impact']}-impact risk {risk['code']}")

    now = utc_now()
    with transaction(conn):
        conn.execute(
            "UPDATE risks SET status = ?, updated_at = ? WHERE id = ?",
            (status, now, risk_id),
        )
        record_audit(
            conn,
            actor=actor,
            entity_type="risk",
            entity_id=risk_id,
            project_id=risk["project_id"],
            action="update_risk_status",
            reason=reason.strip(),
            details={"code": risk["code"], "from": risk["status"], "to": status},
        )
    return dict(conn.execute("SELECT * FROM risks WHERE id = ?", (risk_id,)).fetchone())


# --- Quality Gates A-G & Honest Verifications ---

def list_quality_gates(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    return rows_to_dicts(
        conn.execute(
            """
            SELECT q.*, r.display_name AS reviewer_role_name
            FROM quality_gates q
            LEFT JOIN roles r ON r.id = q.reviewer_role_id
            WHERE q.project_id = ?
            ORDER BY q.gate_code ASC
            """,
            (project_id,),
        ).fetchall()
    )


def evaluate_quality_gate(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    gate_code: str,
    actor: ActorContext,
    status: str,
    evidence_notes: str,
    reviewer_role_id: int | None = None,
) -> dict[str, Any]:
    project = get_project(conn, project_id)
    enforce_project_not_halted(project["operational_control"], "evaluate quality gate")
    require_commander_or_owner(actor, f"evaluate quality gate {gate_code}")

    if status not in {"not_started", "in_review", "passed", "blocked", "failed"}:
        raise ValidationError(f"Invalid quality gate status '{status}'.")
    if status == "passed" and not evidence_notes.strip():
        raise ValidationError(f"Gate {gate_code} cannot be marked 'passed' without recorded evidence.")
    row = conn.execute(
        "SELECT * FROM quality_gates WHERE project_id = ? AND gate_code = ?",
        (project_id, gate_code.upper()),
    ).fetchone()
    if not row:
        raise NotFoundError(f"Quality Gate {gate_code} not found on project #{project_id}.")

    now = utc_now()
    with transaction(conn):
        conn.execute(
            """
            UPDATE quality_gates
            SET status = ?, reviewer_role_id = ?, evidence_notes = ?, evaluated_by = ?, evaluated_at = ?
            WHERE id = ?
            """,
            (status, reviewer_role_id, evidence_notes.strip(), actor.actor_name, now, row["id"]),
        )
        record_audit(
            conn,
            actor=actor,
            entity_type="quality_gate",
            entity_id=row["id"],
            project_id=project_id,
            action="evaluate_quality_gate",
            reason=f"Gate {gate_code.upper()} marked {status}: {evidence_notes.strip()}",
            details={"gate_code": gate_code.upper(), "status": status},
        )
    return dict(conn.execute("SELECT * FROM quality_gates WHERE id = ?", (row["id"],)).fetchone())


def list_verifications(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    return rows_to_dicts(
        conn.execute(
            """
            SELECT v.*, r.display_name AS verifier_role_name, r.marvel_identity AS verifier_marvel,
                   w.code AS work_item_code
            FROM verifications v
            JOIN roles r ON r.id = v.verifier_role_id
            LEFT JOIN work_items w ON w.id = v.work_item_id
            WHERE v.project_id = ?
            ORDER BY v.id DESC
            """,
            (project_id,),
        ).fetchall()
    )


def record_verification(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    actor: ActorContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Record an independent verification check using honest 6-state outcomes (docs/08 §3 & §9)."""
    project = get_project(conn, project_id)
    enforce_project_not_halted(project["operational_control"], "record verification check")

    category = str(payload.get("category", "functional_test")).strip().lower()
    title = str(payload.get("title", "")).strip()
    outcome = str(payload.get("outcome", "not_run")).strip().lower()
    defect_severity = str(payload.get("defect_severity", "none")).strip().lower()
    evidence_summary = str(payload.get("evidence_summary", "")).strip()
    verifier_role_id = payload.get("verifier_role_id")

    if not title or not evidence_summary or verifier_role_id in (None, ""):
        raise ValidationError("title, verifier_role_id, and evidence_summary are required.")
    if category not in VERIFICATION_CATEGORIES:
        raise ValidationError(f"Invalid verification category '{category}'.")
    if outcome not in VERIFICATION_OUTCOMES:
        raise ValidationError(f"outcome must be one of {VERIFICATION_OUTCOMES} (docs/08 §9).")
    if defect_severity not in DEFECT_SEVERITIES:
        raise ValidationError(f"defect_severity must be one of {DEFECT_SEVERITIES}.")

    verifier_role_id = int(verifier_role_id)
    get_role_by_id(conn, verifier_role_id)

    work_item_id = payload.get("work_item_id")
    if work_item_id not in (None, ""):
        work_item_id = int(work_item_id)
        wi = get_work_item(conn, work_item_id)
        if wi["project_id"] != project_id:
            raise ValidationError("work_item_id does not belong to this project.")
        # Enforce independent verification: creator cannot be sole verifier (docs/08 §3)
        enforce_independent_reviewer(wi["owner_role_id"], verifier_role_id, f"verification of {wi['code']}")
    else:
        work_item_id = None

    now = utc_now()
    with transaction(conn):
        cur = conn.execute(
            """
            INSERT INTO verifications (
                project_id, work_item_id, category, title, verifier_role_id,
                outcome, defect_severity, command_or_method, evidence_summary,
                verified_by, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                work_item_id,
                category,
                title,
                verifier_role_id,
                outcome,
                defect_severity,
                str(payload.get("command_or_method", "")).strip(),
                evidence_summary,
                actor.actor_name,
                now,
            ),
        )
        vid = int(cur.lastrowid)
        record_audit(
            conn,
            actor=actor,
            entity_type="verification",
            entity_id=vid,
            project_id=project_id,
            action="record_verification",
            reason=f"Verification '{title}' recorded as {outcome}",
            details={"category": category, "outcome": outcome, "defect_severity": defect_severity},
        )
    return dict(conn.execute("SELECT * FROM verifications WHERE id = ?", (vid,)).fetchone())


# --- Release Readiness & Final Handover / Closure ---

def list_releases(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    items = rows_to_dicts(
        conn.execute("SELECT * FROM releases WHERE project_id = ? ORDER BY id DESC", (project_id,)).fetchall()
    )
    for item in items:
        try:
            item["blockers"] = json.loads(item["blockers_json"])
        except json.JSONDecodeError:
            item["blockers"] = []
    return items


def create_or_evaluate_release(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    actor: ActorContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Prepare a release package and evaluate all 6 mandatory release blockers (docs/08 §8)."""
    project = get_project(conn, project_id)
    enforce_project_not_halted(project["operational_control"], "prepare release")
    require_commander_or_owner(actor, "prepare release package")

    version = str(payload.get("version", "")).strip()
    title = str(payload.get("title", "")).strip()
    package_inventory = str(payload.get("package_inventory", "")).strip()
    rollback_plan = str(payload.get("rollback_plan", "")).strip()
    if not version or not title or not package_inventory:
        raise ValidationError("version, title, and package_inventory are required.")

    verifications = list_verifications(conn, project_id)
    risks = list_risks(conn, project_id)
    approvals = list_approvals(conn, project_id=project_id)
    artifacts = list_artifacts(conn, project_id)

    blockers = evaluate_release_blockers(
        verifications=verifications,
        risks=risks,
        approvals=approvals,
        rollback_plan=rollback_plan,
        evidence_count=len(artifacts) + len(verifications),
    )

    approved_release = next(
        (a for a in approvals if a["approval_type"] == "production_release" and a["status"] == "approved"),
        None,
    )
    status = "blocked" if blockers else "ready"
    now = utc_now()

    with transaction(conn):
        cur = conn.execute(
            """
            INSERT INTO releases (
                project_id, version, title, package_inventory, rollback_plan,
                operational_readiness, known_risks, status, blockers_json,
                approval_id, prepared_by, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                version,
                title,
                package_inventory,
                rollback_plan,
                str(payload.get("operational_readiness", "")).strip(),
                str(payload.get("known_risks", "")).strip(),
                status,
                json.dumps(blockers, ensure_ascii=False),
                approved_release["id"] if approved_release else None,
                actor.actor_name,
                now,
                now,
            ),
        )
        rid = int(cur.lastrowid)
        record_audit(
            conn,
            actor=actor,
            entity_type="release",
            entity_id=rid,
            project_id=project_id,
            action="prepare_release",
            reason=f"Release {version} evaluated as {status} ({len(blockers)} blockers)",
            details={"version": version, "status": status, "blockers": blockers},
        )
    out = dict(conn.execute("SELECT * FROM releases WHERE id = ?", (rid,)).fetchone())
    out["blockers"] = blockers
    return out


def execute_release(
    conn: sqlite3.Connection,
    *,
    release_id: int,
    actor: ActorContext,
    reason: str,
) -> dict[str, Any]:
    """Authorize and execute a release only when all 6 release blockers are clear and Zak approves."""
    row = conn.execute("SELECT * FROM releases WHERE id = ?", (release_id,)).fetchone()
    if not row:
        raise NotFoundError(f"Release #{release_id} not found.")
    rel = dict(row)
    project = get_project(conn, rel["project_id"])
    enforce_project_not_halted(project["operational_control"], "execute release")
    require_owner(actor, f"execute production release {rel['version']}")

    verifications = list_verifications(conn, rel["project_id"])
    risks = list_risks(conn, rel["project_id"])
    approvals = list_approvals(conn, project_id=rel["project_id"])
    artifacts = list_artifacts(conn, rel["project_id"])

    blockers = evaluate_release_blockers(
        verifications=verifications,
        risks=risks,
        approvals=approvals,
        rollback_plan=rel["rollback_plan"],
        evidence_count=len(artifacts) + len(verifications),
    )
    now = utc_now()
    if blockers:
        with transaction(conn):
            conn.execute(
                "UPDATE releases SET status = 'blocked', blockers_json = ?, updated_at = ? WHERE id = ?",
                (json.dumps(blockers, ensure_ascii=False), now, release_id),
            )
        raise GovernanceBlockedError(
            f"Release {rel['version']} is BLOCKED by {len(blockers)} unresolved release gate rule(s) (docs/08 §8).",
            details={"blockers": blockers},
        )

    approved_release = next(
        (a for a in approvals if a["approval_type"] == "production_release" and a["status"] == "approved"),
        None,
    )
    with transaction(conn):
        conn.execute(
            """
            UPDATE releases
            SET status = 'released', blockers_json = '[]', approval_id = ?,
                released_by = ?, released_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (approved_release["id"] if approved_release else None, actor.actor_name, now, now, release_id),
        )
        conn.execute(
            "UPDATE projects SET operating_stage = 'handover', status = 'Released', updated_at = ? WHERE id = ?",
            (now, rel["project_id"]),
        )
        record_audit(
            conn,
            actor=actor,
            entity_type="release",
            entity_id=release_id,
            project_id=rel["project_id"],
            action="execute_release",
            reason=reason.strip() or f"Released {rel['version']}",
            details={"version": rel["version"]},
        )
    out = dict(conn.execute("SELECT * FROM releases WHERE id = ?", (release_id,)).fetchone())
    out["blockers"] = []
    return out


def get_handover(conn: sqlite3.Connection, project_id: int) -> dict[str, Any] | None:
    return row_to_dict(
        conn.execute("SELECT * FROM handovers WHERE project_id = ?", (project_id,)).fetchone()
    )


def save_handover(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    actor: ActorContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Create or update the Final Handover record (docs/06 §10)."""
    project = get_project(conn, project_id)
    enforce_project_not_halted(project["operational_control"], "prepare handover package")
    require_commander_or_owner(actor, "prepare final handover record")

    deliverable_inventory = str(payload.get("deliverable_inventory", "")).strip()
    operator_instructions = str(payload.get("operator_instructions", "")).strip()
    verification_summary = str(payload.get("verification_summary", "")).strip()
    known_limitations = str(payload.get("known_limitations", "")).strip()
    if not deliverable_inventory or not operator_instructions or not verification_summary or not known_limitations:
        raise ValidationError(
            "deliverable_inventory, operator_instructions, verification_summary, and known_limitations are required (docs/06 §10)."
        )

    release_id = payload.get("release_id")
    release_id = int(release_id) if release_id not in (None, "") else None
    now = utc_now()
    existing = get_handover(conn, project_id)

    with transaction(conn):
        if existing:
            conn.execute(
                """
                UPDATE handovers SET
                    release_id = ?, deliverable_inventory = ?, operator_instructions = ?,
                    deployment_notes = ?, verification_summary = ?, known_limitations = ?,
                    open_issues_risks = ?, maintenance_recommendations = ?, lessons_learned = ?,
                    updated_at = ?
                WHERE project_id = ?
                """,
                (
                    release_id,
                    deliverable_inventory,
                    operator_instructions,
                    str(payload.get("deployment_notes", "")).strip(),
                    verification_summary,
                    known_limitations,
                    str(payload.get("open_issues_risks", "")).strip(),
                    str(payload.get("maintenance_recommendations", "")).strip(),
                    str(payload.get("lessons_learned", "")).strip(),
                    now,
                    project_id,
                ),
            )
            hid = existing["id"]
        else:
            cur = conn.execute(
                """
                INSERT INTO handovers (
                    project_id, release_id, deliverable_inventory, operator_instructions,
                    deployment_notes, verification_summary, known_limitations,
                    open_issues_risks, maintenance_recommendations, lessons_learned,
                    acceptance_status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)
                """,
                (
                    project_id,
                    release_id,
                    deliverable_inventory,
                    operator_instructions,
                    str(payload.get("deployment_notes", "")).strip(),
                    verification_summary,
                    known_limitations,
                    str(payload.get("open_issues_risks", "")).strip(),
                    str(payload.get("maintenance_recommendations", "")).strip(),
                    str(payload.get("lessons_learned", "")).strip(),
                    now,
                    now,
                ),
            )
            hid = int(cur.lastrowid)
        record_audit(
            conn,
            actor=actor,
            entity_type="handover",
            entity_id=hid,
            project_id=project_id,
            action="save_handover",
            reason="Prepared/updated final handover dossier",
        )
    return get_handover(conn, project_id)  # type: ignore[return-value]


def accept_handover_and_close(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    actor: ActorContext,
    acceptance_status: str,
    acceptance_notes: str,
) -> dict[str, Any]:
    """Owner final delivery acceptance and controlled project closure (docs/02 §9, docs/03 §2)."""
    require_owner(actor, "accept final handover and close project")
    if acceptance_status not in {"accepted", "rejected", "closed_with_exceptions"}:
        raise ValidationError("acceptance_status must be accepted, rejected, or closed_with_exceptions.")
    if not acceptance_notes.strip():
        raise ValidationError("Acceptance/closure notes are required.")

    handover = get_handover(conn, project_id)
    if not handover:
        raise GovernanceBlockedError(
            "Cannot close project without a completed Final Handover record disclosing deliverables and known limitations (docs/02 §9)."
        )

    now = utc_now()
    with transaction(conn):
        conn.execute(
            """
            UPDATE handovers
            SET acceptance_status = ?, accepted_by = ?, acceptance_notes = ?, accepted_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (acceptance_status, actor.actor_name, acceptance_notes.strip(), now, now, handover["id"]),
        )
        if acceptance_status in {"accepted", "closed_with_exceptions"}:
            conn.execute(
                """
                UPDATE projects
                SET status = 'Accepted', operating_stage = 'learn', operational_control = 'closed',
                    control_reason = ?, control_actor = ?, control_updated_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (acceptance_notes.strip(), actor.actor_name, now, now, project_id),
            )
        else:
            conn.execute(
                "UPDATE projects SET status = 'Rejected', updated_at = ? WHERE id = ?",
                (now, project_id),
            )
        record_audit(
            conn,
            actor=actor,
            entity_type="handover",
            entity_id=handover["id"],
            project_id=project_id,
            action=f"handover_{acceptance_status}",
            reason=acceptance_notes.strip(),
            details={"acceptance_status": acceptance_status},
        )
    return get_handover(conn, project_id)  # type: ignore[return-value]
