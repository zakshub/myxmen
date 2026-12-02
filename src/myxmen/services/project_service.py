"""Project & feature intake, definition, requirements, assumptions, discovery, and owner controls."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from myxmen.db.connection import row_to_dict, rows_to_dicts, transaction
from myxmen.domain.constants import (
    ASSUMPTION_STATUSES,
    EVIDENCE_EPISTEMIC_TYPES,
    OPERATING_STAGES,
    PRIORITIES,
    QUALITY_GATES,
    REQUIREMENT_STATUSES,
    REQUIREMENT_TYPES,
    SENSITIVITY_LEVELS,
    WORK_TYPES,
)
from myxmen.domain.governance import (
    ActorContext,
    enforce_project_not_halted,
    enforce_status_transition,
    require_commander_or_owner,
    require_owner,
)
from myxmen.errors import NotFoundError, ValidationError
from myxmen.services.audit_service import record_audit, utc_now
from myxmen.services.org_service import get_commander_role


def _next_project_code(conn: sqlite3.Connection, work_type: str) -> str:
    prefix = "PRJ" if work_type == "project" else "FTR"
    row = conn.execute("SELECT COUNT(*) AS c FROM projects").fetchone()
    n = int(row["c"]) + 1
    while True:
        code = f"MYX-{prefix}-{n:03d}"
        exists = conn.execute("SELECT 1 FROM projects WHERE code = ?", (code,)).fetchone()
        if not exists:
            return code
        n += 1


def list_projects(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT p.*,
               (SELECT COUNT(*) FROM work_items w WHERE w.project_id = p.id) AS work_item_count,
               (SELECT COUNT(*) FROM work_items w WHERE w.project_id = p.id AND w.status = 'Blocked') AS blocked_count,
               (SELECT COUNT(*) FROM approvals a WHERE a.project_id = p.id AND a.status = 'pending') AS pending_approvals_count,
               (SELECT COUNT(*) FROM risks r WHERE r.project_id = p.id AND r.status NOT IN ('closed')) AS open_risks_count,
               (SELECT COUNT(*) FROM requirements req WHERE req.project_id = p.id) AS requirements_count
        FROM projects p
        ORDER BY p.updated_at DESC, p.id DESC
        """
    ).fetchall()
    return rows_to_dicts(rows)


def get_project(conn: sqlite3.Connection, project_id: int) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT p.*, r.display_name AS commander_name, r.marvel_identity AS commander_marvel
        FROM projects p
        JOIN roles r ON r.id = p.commander_role_id
        WHERE p.id = ?
        """,
        (project_id,),
    ).fetchone()
    if not row:
        raise NotFoundError(f"Project #{project_id} not found.")
    return dict(row)


def create_project_intake(
    conn: sqlite3.Connection,
    *,
    actor: ActorContext,
    payload: dict[str, Any],
    is_demo: bool = False,
) -> dict[str, Any]:
    """Create a project or single feature intake record and initialize Quality Gates A-G."""
    work_type = str(payload.get("work_type", "project")).strip().lower()
    if work_type not in WORK_TYPES:
        raise ValidationError(f"work_type must be one of {WORK_TYPES}.")

    title = str(payload.get("title", "")).strip()
    requestor = str(payload.get("requestor", actor.actor_name)).strip() or actor.actor_name
    problem_statement = str(payload.get("problem_statement", "")).strip()
    desired_outcome = str(payload.get("desired_outcome", "")).strip()
    if not title:
        raise ValidationError("Project or feature title is required.")
    if not problem_statement:
        raise ValidationError("Problem or opportunity statement is required (docs/06 §1).")
    if not desired_outcome:
        raise ValidationError("Desired outcome is required (docs/06 §1).")

    priority = str(payload.get("priority", "medium")).strip().lower()
    if priority not in PRIORITIES:
        raise ValidationError(f"Invalid priority '{priority}'.")

    sensitivity = str(payload.get("data_sensitivity", "internal")).strip().lower()
    if sensitivity not in SENSITIVITY_LEVELS:
        raise ValidationError(f"Invalid data_sensitivity '{sensitivity}'.")

    parent_project_id = payload.get("parent_project_id")
    if parent_project_id is not None and parent_project_id != "":
        parent_project_id = int(parent_project_id)
        get_project(conn, parent_project_id)
    else:
        parent_project_id = None

    commander = get_commander_role(conn)
    code = str(payload.get("code", "")).strip() or _next_project_code(conn, work_type)
    now = utc_now()

    with transaction(conn):
        cur = conn.execute(
            """
            INSERT INTO projects (
                code, work_type, parent_project_id, title, requestor, stakeholders_summary,
                problem_statement, desired_outcome, context_notes, scope_summary,
                constraints, exclusions, target_users, target_timing, known_dependencies,
                data_sensitivity, risk_indicators, operating_stage, status,
                operational_control, priority, commander_role_id, is_demo,
                created_by, created_at, updated_at
            ) VALUES (
                ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?, ?, ?, ?,
                ?, ?, 'receive', 'Proposed',
                'active', ?, ?, ?,
                ?, ?, ?
            )
            """,
            (
                code,
                work_type,
                parent_project_id,
                title,
                requestor,
                str(payload.get("stakeholders_summary", "")).strip(),
                problem_statement,
                desired_outcome,
                str(payload.get("context_notes", "")).strip(),
                str(payload.get("scope_summary", "")).strip(),
                str(payload.get("constraints", "")).strip(),
                str(payload.get("exclusions", "")).strip(),
                str(payload.get("target_users", "")).strip(),
                str(payload.get("target_timing", "")).strip(),
                str(payload.get("known_dependencies", "")).strip(),
                sensitivity,
                str(payload.get("risk_indicators", "")).strip(),
                priority,
                commander["id"],
                1 if is_demo else 0,
                actor.actor_name,
                now,
                now,
            ),
        )
        project_id = int(cur.lastrowid)

        # Initialize Quality Gates A-G (docs/08 §2)
        for gate_code, gate_name, criteria in QUALITY_GATES:
            conn.execute(
                """
                INSERT INTO quality_gates (project_id, gate_code, gate_name, criteria, status)
                VALUES (?, ?, ?, ?, 'not_started')
                """,
                (project_id, gate_code, gate_name, criteria),
            )

        # Record local operational inbox briefing for Sirfaraz
        conn.execute(
            """
            INSERT INTO inbox_messages (
                project_id, adapter_name, direction, sender, recipient, subject, body, created_at
            ) VALUES (?, 'local_inbox', 'outbound_briefing', ?, 'Sirfaraz', ?, ?, ?)
            """,
            (
                project_id,
                actor.actor_name,
                f"New {work_type} intake: {code} — {title}",
                f"Intake logged by {actor.actor_name}. Outcome: {desired_outcome}",
                now,
            ),
        )

        record_audit(
            conn,
            actor=actor,
            entity_type="project",
            entity_id=project_id,
            project_id=project_id,
            action="create_intake",
            reason=f"Created {work_type} intake {code}",
            details={"code": code, "work_type": work_type, "title": title, "is_demo": is_demo},
        )
    return get_project(conn, project_id)


def update_project_definition(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    actor: ActorContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Update project scope, stage, status, or intake context with full auditability."""
    project = get_project(conn, project_id)
    enforce_project_not_halted(project["operational_control"], "update project definition")

    new_status = str(payload.get("status", project["status"])).strip()
    reason = str(payload.get("reason", "")).strip()
    if new_status != project["status"]:
        enforce_status_transition(
            project["status"], new_status, reason, actor=actor, entity_label=f"project {project['code']}"
        )

    new_stage = str(payload.get("operating_stage", project["operating_stage"])).strip().lower()
    if new_stage not in OPERATING_STAGES:
        raise ValidationError(f"Invalid operating_stage '{new_stage}'.")

    priority = str(payload.get("priority", project["priority"])).strip().lower()
    if priority not in PRIORITIES:
        raise ValidationError(f"Invalid priority '{priority}'.")

    sensitivity = str(payload.get("data_sensitivity", project["data_sensitivity"])).strip().lower()
    if sensitivity not in SENSITIVITY_LEVELS:
        raise ValidationError(f"Invalid data_sensitivity '{sensitivity}'.")

    now = utc_now()
    with transaction(conn):
        conn.execute(
            """
            UPDATE projects SET
                title = ?,
                stakeholders_summary = ?,
                problem_statement = ?,
                desired_outcome = ?,
                context_notes = ?,
                scope_summary = ?,
                constraints = ?,
                exclusions = ?,
                target_users = ?,
                target_timing = ?,
                known_dependencies = ?,
                data_sensitivity = ?,
                risk_indicators = ?,
                operating_stage = ?,
                status = ?,
                priority = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                str(payload.get("title", project["title"])).strip() or project["title"],
                str(payload.get("stakeholders_summary", project["stakeholders_summary"])).strip(),
                str(payload.get("problem_statement", project["problem_statement"])).strip(),
                str(payload.get("desired_outcome", project["desired_outcome"])).strip(),
                str(payload.get("context_notes", project["context_notes"])).strip(),
                str(payload.get("scope_summary", project["scope_summary"])).strip(),
                str(payload.get("constraints", project["constraints"])).strip(),
                str(payload.get("exclusions", project["exclusions"])).strip(),
                str(payload.get("target_users", project["target_users"])).strip(),
                str(payload.get("target_timing", project["target_timing"])).strip(),
                str(payload.get("known_dependencies", project["known_dependencies"])).strip(),
                sensitivity,
                str(payload.get("risk_indicators", project["risk_indicators"])).strip(),
                new_stage,
                new_status,
                priority,
                now,
                project_id,
            ),
        )
        record_audit(
            conn,
            actor=actor,
            entity_type="project",
            entity_id=project_id,
            project_id=project_id,
            action="update_definition",
            reason=reason or "Updated project definition/stage",
            details={
                "old_stage": project["operating_stage"],
                "new_stage": new_stage,
                "old_status": project["status"],
                "new_status": new_status,
            },
        )
    return get_project(conn, project_id)


def set_project_control(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    actor: ActorContext,
    control: str,
    reason: str,
) -> dict[str, Any]:
    """Owner-reserved Pause / Resume / Stop command (docs/03 §2, docs/07 §6)."""
    control = control.strip().lower()
    if control not in {"active", "paused", "stopped"}:
        raise ValidationError("control must be 'active' (resume), 'paused', or 'stopped'.")
    if not reason or not reason.strip():
        raise ValidationError(f"An explicit reason is required to set project control to '{control}'.")

    require_owner(actor, f"set project operational control to '{control}'")
    project = get_project(conn, project_id)
    now = utc_now()

    with transaction(conn):
        conn.execute(
            """
            UPDATE projects
            SET operational_control = ?, control_reason = ?, control_actor = ?,
                control_updated_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (control, reason.strip(), actor.actor_name, now, now, project_id),
        )
        conn.execute(
            """
            INSERT INTO inbox_messages (
                project_id, adapter_name, direction, sender, recipient, subject, body, created_at
            ) VALUES (?, 'local_inbox', 'escalation_alert', ?, 'Sirfaraz', ?, ?, ?)
            """,
            (
                project_id,
                actor.actor_name,
                f"OWNER CONTROL [{control.upper()}]: {project['code']}",
                f"{actor.actor_name} set project {project['code']} to {control.upper()}. Reason: {reason.strip()}",
                now,
            ),
        )
        record_audit(
            conn,
            actor=actor,
            entity_type="project",
            entity_id=project_id,
            project_id=project_id,
            action=f"owner_control_{control}",
            reason=reason.strip(),
            details={
                "previous_control": project["operational_control"],
                "new_control": control,
            },
        )
    return get_project(conn, project_id)


# --- Requirements ---

def list_requirements(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    return rows_to_dicts(
        conn.execute(
            "SELECT * FROM requirements WHERE project_id = ? ORDER BY id ASC",
            (project_id,),
        ).fetchall()
    )


def create_requirement(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    actor: ActorContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    project = get_project(conn, project_id)
    enforce_project_not_halted(project["operational_control"], "add requirement")

    req_type = str(payload.get("req_type", "functional")).strip().lower()
    if req_type not in REQUIREMENT_TYPES:
        raise ValidationError(f"req_type must be one of {REQUIREMENT_TYPES}.")
    title = str(payload.get("title", "")).strip()
    description = str(payload.get("description", "")).strip()
    acceptance_criteria = str(payload.get("acceptance_criteria", "")).strip()
    priority = str(payload.get("priority", "medium")).strip().lower()
    status = str(payload.get("status", "draft")).strip().lower()

    if not title or not description or not acceptance_criteria:
        raise ValidationError("title, description, and testable acceptance_criteria are required.")
    if priority not in PRIORITIES:
        raise ValidationError(f"Invalid priority '{priority}'.")
    if status not in REQUIREMENT_STATUSES:
        raise ValidationError(f"Invalid requirement status '{status}'.")

    count = conn.execute(
        "SELECT COUNT(*) AS c FROM requirements WHERE project_id = ?", (project_id,)
    ).fetchone()["c"]
    code = str(payload.get("code", "")).strip() or f"REQ-{count + 1:03d}"
    now = utc_now()

    with transaction(conn):
        cur = conn.execute(
            """
            INSERT INTO requirements (
                project_id, code, req_type, title, description, acceptance_criteria,
                priority, status, created_by, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                code,
                req_type,
                title,
                description,
                acceptance_criteria,
                priority,
                status,
                actor.actor_name,
                now,
                now,
            ),
        )
        req_id = int(cur.lastrowid)
        record_audit(
            conn,
            actor=actor,
            entity_type="requirement",
            entity_id=req_id,
            project_id=project_id,
            action="create_requirement",
            reason=f"Added {code}: {title}",
            details={"code": code, "req_type": req_type, "priority": priority},
        )
    return dict(conn.execute("SELECT * FROM requirements WHERE id = ?", (req_id,)).fetchone())


def update_requirement_status(
    conn: sqlite3.Connection,
    *,
    requirement_id: int,
    actor: ActorContext,
    status: str,
    reason: str = "",
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM requirements WHERE id = ?", (requirement_id,)).fetchone()
    if not row:
        raise NotFoundError(f"Requirement #{requirement_id} not found.")
    req = dict(row)
    project = get_project(conn, req["project_id"])
    enforce_project_not_halted(project["operational_control"], "update requirement")
    if status not in REQUIREMENT_STATUSES:
        raise ValidationError(f"Invalid requirement status '{status}'.")
    now = utc_now()
    with transaction(conn):
        conn.execute(
            "UPDATE requirements SET status = ?, updated_at = ? WHERE id = ?",
            (status, now, requirement_id),
        )
        record_audit(
            conn,
            actor=actor,
            entity_type="requirement",
            entity_id=requirement_id,
            project_id=req["project_id"],
            action="update_requirement_status",
            reason=reason or f"Changed {req['code']} to {status}",
            details={"old_status": req["status"], "new_status": status},
        )
    return dict(conn.execute("SELECT * FROM requirements WHERE id = ?", (requirement_id,)).fetchone())


# --- Assumptions & Clarifications ---

def list_assumptions(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    return rows_to_dicts(
        conn.execute(
            """
            SELECT a.*, r.display_name AS owner_role_name
            FROM assumptions a
            LEFT JOIN roles r ON r.id = a.owner_role_id
            WHERE a.project_id = ?
            ORDER BY a.id ASC
            """,
            (project_id,),
        ).fetchall()
    )


def create_assumption(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    actor: ActorContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    project = get_project(conn, project_id)
    enforce_project_not_halted(project["operational_control"], "record assumption")

    statement = str(payload.get("statement", "")).strip()
    if not statement:
        raise ValidationError("Assumption statement is required.")
    confidence = str(payload.get("confidence", "medium")).strip().lower()
    if confidence not in {"high", "medium", "low"}:
        raise ValidationError("confidence must be high, medium, or low.")
    owner_role_id = payload.get("owner_role_id")
    owner_role_id = int(owner_role_id) if owner_role_id not in (None, "") else None
    now = utc_now()

    with transaction(conn):
        cur = conn.execute(
            """
            INSERT INTO assumptions (
                project_id, statement, clarification_question, confidence, validation_plan,
                status, owner_role_id, resolution_notes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'open', ?, '', ?, ?)
            """,
            (
                project_id,
                statement,
                str(payload.get("clarification_question", "")).strip(),
                confidence,
                str(payload.get("validation_plan", "")).strip(),
                owner_role_id,
                now,
                now,
            ),
        )
        aid = int(cur.lastrowid)
        record_audit(
            conn,
            actor=actor,
            entity_type="assumption",
            entity_id=aid,
            project_id=project_id,
            action="create_assumption",
            reason="Recorded assumption/clarification item",
            details={"statement": statement[:140], "confidence": confidence},
        )
    return dict(conn.execute("SELECT * FROM assumptions WHERE id = ?", (aid,)).fetchone())


def update_assumption(
    conn: sqlite3.Connection,
    *,
    assumption_id: int,
    actor: ActorContext,
    status: str,
    resolution_notes: str = "",
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM assumptions WHERE id = ?", (assumption_id,)).fetchone()
    if not row:
        raise NotFoundError(f"Assumption #{assumption_id} not found.")
    if status not in ASSUMPTION_STATUSES:
        raise ValidationError(f"status must be one of {ASSUMPTION_STATUSES}.")
    now = utc_now()
    with transaction(conn):
        conn.execute(
            "UPDATE assumptions SET status = ?, resolution_notes = ?, updated_at = ? WHERE id = ?",
            (status, resolution_notes.strip(), now, assumption_id),
        )
        record_audit(
            conn,
            actor=actor,
            entity_type="assumption",
            entity_id=assumption_id,
            project_id=row["project_id"],
            action="update_assumption",
            reason=resolution_notes.strip() or f"Marked assumption {status}",
            details={"old_status": row["status"], "new_status": status},
        )
    return dict(conn.execute("SELECT * FROM assumptions WHERE id = ?", (assumption_id,)).fetchone())


# --- Discovery Evidence Register ---

def list_discovery_evidence(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    return rows_to_dicts(
        conn.execute(
            """
            SELECT e.*, r.display_name AS author_role_name
            FROM discovery_evidence e
            LEFT JOIN roles r ON r.id = e.author_role_id
            WHERE e.project_id = ?
            ORDER BY e.id DESC
            """,
            (project_id,),
        ).fetchall()
    )


def create_discovery_evidence(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    actor: ActorContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    project = get_project(conn, project_id)
    enforce_project_not_halted(project["operational_control"], "record discovery evidence")

    title = str(payload.get("title", "")).strip()
    summary = str(payload.get("summary", "")).strip()
    epistemic_type = str(payload.get("epistemic_type", "source_backed")).strip().lower()
    sensitivity = str(payload.get("sensitivity", "internal")).strip().lower()
    if not title or not summary:
        raise ValidationError("title and summary are required.")
    if epistemic_type not in EVIDENCE_EPISTEMIC_TYPES:
        raise ValidationError(f"epistemic_type must be one of {EVIDENCE_EPISTEMIC_TYPES}.")
    if sensitivity not in SENSITIVITY_LEVELS:
        raise ValidationError(f"Invalid sensitivity '{sensitivity}'.")

    author_role_id = payload.get("author_role_id")
    author_role_id = int(author_role_id) if author_role_id not in (None, "") else None
    now = utc_now()

    with transaction(conn):
        cur = conn.execute(
            """
            INSERT INTO discovery_evidence (
                project_id, title, epistemic_type, summary, source_reference,
                author_role_id, sensitivity, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                title,
                epistemic_type,
                summary,
                str(payload.get("source_reference", "")).strip(),
                author_role_id,
                sensitivity,
                now,
            ),
        )
        eid = int(cur.lastrowid)
        record_audit(
            conn,
            actor=actor,
            entity_type="discovery_evidence",
            entity_id=eid,
            project_id=project_id,
            action="create_discovery_evidence",
            reason=f"Logged {epistemic_type}: {title}",
            details={"epistemic_type": epistemic_type, "sensitivity": sensitivity},
        )
    return dict(conn.execute("SELECT * FROM discovery_evidence WHERE id = ?", (eid,)).fetchone())


def list_stakeholders(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    return rows_to_dicts(
        conn.execute(
            "SELECT * FROM stakeholders WHERE project_id = ? ORDER BY id ASC",
            (project_id,),
        ).fetchall()
    )


def create_stakeholder(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    actor: ActorContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    get_project(conn, project_id)
    name = str(payload.get("name", "")).strip()
    role_title = str(payload.get("role_title", "")).strip()
    if not name or not role_title:
        raise ValidationError("name and role_title are required.")
    now = utc_now()
    with transaction(conn):
        cur = conn.execute(
            """
            INSERT INTO stakeholders (project_id, name, role_title, decision_authority, contact_notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                name,
                role_title,
                str(payload.get("decision_authority", "consulted")).strip(),
                str(payload.get("contact_notes", "")).strip(),
                now,
            ),
        )
        sid = int(cur.lastrowid)
        record_audit(
            conn,
            actor=actor,
            entity_type="stakeholder",
            entity_id=sid,
            project_id=project_id,
            action="create_stakeholder",
            reason=f"Added stakeholder {name}",
        )
    return dict(conn.execute("SELECT * FROM stakeholders WHERE id = ?", (sid,)).fetchone())


def export_project_bundle(conn: sqlite3.Connection, project_id: int) -> dict[str, Any]:
    """Export a complete, portable, lock-in-free JSON representation of a project."""
    project = get_project(conn, project_id)
    return {
        "export_schema": "myxmen.project.export.v1",
        "exported_at_utc": utc_now(),
        "project": project,
        "stakeholders": list_stakeholders(conn, project_id),
        "requirements": list_requirements(conn, project_id),
        "assumptions": list_assumptions(conn, project_id),
        "discovery_evidence": list_discovery_evidence(conn, project_id),
        "milestones": rows_to_dicts(
            conn.execute("SELECT * FROM milestones WHERE project_id = ? ORDER BY sequence_order ASC", (project_id,)).fetchall()
        ),
        "work_items": rows_to_dicts(
            conn.execute("SELECT * FROM work_items WHERE project_id = ? ORDER BY id ASC", (project_id,)).fetchall()
        ),
        "work_item_dependencies": rows_to_dicts(
            conn.execute(
                """
                SELECT d.* FROM work_item_dependencies d
                JOIN work_items w ON w.id = d.work_item_id
                WHERE w.project_id = ?
                """,
                (project_id,),
            ).fetchall()
        ),
        "specialist_runs": rows_to_dicts(
            conn.execute("SELECT * FROM specialist_runs WHERE project_id = ? ORDER BY id ASC", (project_id,)).fetchall()
        ),
        "artifacts": rows_to_dicts(
            conn.execute("SELECT * FROM artifacts WHERE project_id = ? ORDER BY id ASC", (project_id,)).fetchall()
        ),
        "decisions": rows_to_dicts(
            conn.execute("SELECT * FROM decisions WHERE project_id = ? ORDER BY id ASC", (project_id,)).fetchall()
        ),
        "approvals": rows_to_dicts(
            conn.execute("SELECT * FROM approvals WHERE project_id = ? ORDER BY id ASC", (project_id,)).fetchall()
        ),
        "risks": rows_to_dicts(
            conn.execute("SELECT * FROM risks WHERE project_id = ? ORDER BY id ASC", (project_id,)).fetchall()
        ),
        "meetings": rows_to_dicts(
            conn.execute("SELECT * FROM meetings WHERE project_id = ? ORDER BY id ASC", (project_id,)).fetchall()
        ),
        "meeting_actions": rows_to_dicts(
            conn.execute("SELECT * FROM meeting_actions WHERE project_id = ? ORDER BY id ASC", (project_id,)).fetchall()
        ),
        "quality_gates": rows_to_dicts(
            conn.execute("SELECT * FROM quality_gates WHERE project_id = ? ORDER BY gate_code ASC", (project_id,)).fetchall()
        ),
        "verifications": rows_to_dicts(
            conn.execute("SELECT * FROM verifications WHERE project_id = ? ORDER BY id ASC", (project_id,)).fetchall()
        ),
        "releases": rows_to_dicts(
            conn.execute("SELECT * FROM releases WHERE project_id = ? ORDER BY id ASC", (project_id,)).fetchall()
        ),
        "handover": row_to_dict(
            conn.execute("SELECT * FROM handovers WHERE project_id = ?", (project_id,)).fetchone()
        ),
        "audit_events": rows_to_dicts(
            conn.execute("SELECT * FROM audit_events WHERE project_id = ? ORDER BY id ASC", (project_id,)).fetchall()
        ),
    }


def render_project_markdown_report(bundle: dict[str, Any]) -> str:
    """Render a clean human-readable Markdown handover/delivery dossier for a project."""
    p = bundle["project"]
    lines = [
        f"# MYXMEN Delivery Dossier — {p['code']}: {p['title']}",
        "",
        f"- **Type:** {p['work_type']}",
        f"- **Stage:** {p['operating_stage']} | **Status:** {p['status']} | **Operational Control:** {p['operational_control']}",
        f"- **Requestor:** {p['requestor']} | **Commander:** {p['commander_name']} ({p['commander_marvel']})",
        f"- **Demo Data:** {'YES (Demo Record)' if p['is_demo'] else 'No (Live Record)'}",
        f"- **Exported At (UTC):** {bundle['exported_at_utc']}",
        "",
        "## 1. Objective, Problem & Scope",
        f"**Problem / Opportunity:** {p['problem_statement']}",
        "",
        f"**Desired Outcome:** {p['desired_outcome']}",
        "",
        f"**Scope:** {p['scope_summary'] or '_Not yet defined_'}",
        "",
        f"**Exclusions:** {p['exclusions'] or '_None recorded_'}",
        "",
        f"**Constraints:** {p['constraints'] or '_None recorded_'}",
        "",
        f"## 2. Requirements ({len(bundle['requirements'])})",
    ]
    for r in bundle["requirements"]:
        lines.append(
            f"- **{r['code']}** [{r['req_type']} / {r['priority']} / {r['status']}]: {r['title']} — AC: {r['acceptance_criteria']}"
        )
    lines.extend(["", f"## 3. Milestones ({len(bundle['milestones'])}) & Work Items ({len(bundle['work_items'])})"])
    for m in bundle["milestones"]:
        lines.append(f"- **{m['code']}** ({m['status']}): {m['title']} — Exit: {m['exit_criteria']}")
    for w in bundle["work_items"]:
        lines.append(
            f"- **{w['code']}** [{w['status']} | {w['priority']}]: {w['title']} — AC: {w['acceptance_criteria']}"
        )
    lines.extend(["", f"## 4. Decisions ({len(bundle['decisions'])}) & Approvals ({len(bundle['approvals'])})"])
    for d in bundle["decisions"]:
        lines.append(f"- **{d['code']}** [{d['status']} | {d['required_tier']}]: {d['statement']} (Rationale: {d['rationale'] or 'pending'})")
    for a in bundle["approvals"]:
        lines.append(f"- **Approval #{a['id']}** [{a['status']} | {a['required_tier']}]: {a['title']} — Resolved by: {a['resolved_by'] or 'pending'}")
    lines.extend(["", f"## 5. Risks ({len(bundle['risks'])}) & Verifications ({len(bundle['verifications'])})"])
    for r in bundle["risks"]:
        lines.append(f"- **{r['code']}** [{r['category']} | {r['likelihood']}/{r['impact']} | {r['status']}]: {r['description']}")
    for v in bundle["verifications"]:
        lines.append(f"- **Check #{v['id']}** [{v['category']} | Outcome: {v['outcome']} | Defect: {v['defect_severity']}]: {v['title']} — {v['evidence_summary']}")
    lines.extend(["", f"## 6. Specialist Runs ({len(bundle['specialist_runs'])})"])
    for sr in bundle["specialist_runs"]:
        lines.append(f"- **Run #{sr['id']}** [Mode: {sr['execution_mode']} | Status: {sr['status']} | Attempt {sr['attempt_number']}]")
    handover = bundle.get("handover")
    if handover:
        lines.extend([
            "",
            "## 7. Final Handover & Acceptance",
            f"- **Acceptance Status:** {handover['acceptance_status']} (by {handover['accepted_by'] or 'pending'})",
            f"- **Deliverable Inventory:** {handover['deliverable_inventory']}",
            f"- **Operator Instructions:** {handover['operator_instructions']}",
            f"- **Known Limitations:** {handover['known_limitations']}",
            f"- **Open Issues & Risks:** {handover['open_issues_risks']}",
        ])
    lines.append("")
    return "\n".join(lines)
