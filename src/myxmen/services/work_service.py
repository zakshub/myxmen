"""Milestones, Work Items, Dependencies (cycle-safe), Sirfaraz Assignment, and Context Packaging."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from myxmen.db.connection import rows_to_dicts, transaction
from myxmen.domain.constants import PRIORITIES, RISK_LEVELS, STATUS_VOCABULARY
from myxmen.domain.governance import (
    ActorContext,
    enforce_independent_reviewer,
    enforce_project_not_halted,
    enforce_status_transition,
    require_commander_or_owner,
)
from myxmen.errors import ConflictError, NotFoundError, ValidationError
from myxmen.services.audit_service import record_audit, utc_now
from myxmen.services.org_service import get_role_by_id
from myxmen.services.project_service import (
    get_project,
    list_assumptions,
    list_discovery_evidence,
    list_requirements,
)


def list_milestones(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    return rows_to_dicts(
        conn.execute(
            """
            SELECT m.*,
                   (SELECT COUNT(*) FROM work_items w WHERE w.milestone_id = m.id) AS total_items,
                   (SELECT COUNT(*) FROM work_items w WHERE w.milestone_id = m.id
                    AND w.status IN ('Verified', 'Ready for Release', 'Released', 'Delivered', 'Accepted')) AS done_items
            FROM milestones m
            WHERE m.project_id = ?
            ORDER BY m.sequence_order ASC, m.id ASC
            """,
            (project_id,),
        ).fetchall()
    )


def create_milestone(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    actor: ActorContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    project = get_project(conn, project_id)
    enforce_project_not_halted(project["operational_control"], "create milestone")
    require_commander_or_owner(actor, "create project milestone")

    title = str(payload.get("title", "")).strip()
    exit_criteria = str(payload.get("exit_criteria", "")).strip()
    if not title or not exit_criteria:
        raise ValidationError("Milestone title and measurable exit_criteria are required.")

    count = conn.execute(
        "SELECT COUNT(*) AS c FROM milestones WHERE project_id = ?", (project_id,)
    ).fetchone()["c"]
    seq = int(payload.get("sequence_order", count + 1))
    code = str(payload.get("code", "")).strip() or f"M{seq}"
    status = str(payload.get("status", "Planned")).strip()
    if status not in STATUS_VOCABULARY:
        raise ValidationError(f"Invalid milestone status '{status}'.")
    now = utc_now()

    with transaction(conn):
        cur = conn.execute(
            """
            INSERT INTO milestones (
                project_id, code, title, description, exit_criteria,
                sequence_order, target_date, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                code,
                title,
                str(payload.get("description", "")).strip(),
                exit_criteria,
                seq,
                str(payload.get("target_date", "")).strip(),
                status,
                now,
                now,
            ),
        )
        mid = int(cur.lastrowid)
        record_audit(
            conn,
            actor=actor,
            entity_type="milestone",
            entity_id=mid,
            project_id=project_id,
            action="create_milestone",
            reason=f"Created milestone {code}: {title}",
        )
    return dict(conn.execute("SELECT * FROM milestones WHERE id = ?", (mid,)).fetchone())


def list_work_items(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    items = rows_to_dicts(
        conn.execute(
            """
            SELECT w.*,
                   m.code AS milestone_code, m.title AS milestone_title,
                   o.display_name AS owner_role_name, o.marvel_identity AS owner_marvel,
                   o.slug AS owner_role_slug, o.execution_capability AS owner_capability,
                   rev.display_name AS reviewer_role_name, rev.marvel_identity AS reviewer_marvel,
                   rev.slug AS reviewer_role_slug,
                   (SELECT COUNT(*) FROM artifacts a WHERE a.work_item_id = w.id) AS artifact_count,
                   (SELECT COUNT(*) FROM specialist_runs s WHERE s.work_item_id = w.id) AS run_count
            FROM work_items w
            LEFT JOIN milestones m ON m.id = w.milestone_id
            JOIN roles o ON o.id = w.owner_role_id
            LEFT JOIN roles rev ON rev.id = w.reviewer_role_id
            WHERE w.project_id = ?
            ORDER BY w.id ASC
            """,
            (project_id,),
        ).fetchall()
    )
    dep_rows = rows_to_dicts(
        conn.execute(
            """
            SELECT d.work_item_id, d.depends_on_item_id, dep.code AS depends_on_code,
                   dep.title AS depends_on_title, dep.status AS depends_on_status
            FROM work_item_dependencies d
            JOIN work_items w ON w.id = d.work_item_id
            JOIN work_items dep ON dep.id = d.depends_on_item_id
            WHERE w.project_id = ?
            """,
            (project_id,),
        ).fetchall()
    )
    dep_map: dict[int, list[dict[str, Any]]] = {}
    for d in dep_rows:
        dep_map.setdefault(d["work_item_id"], []).append(d)
    for item in items:
        item["dependencies"] = dep_map.get(item["id"], [])
    return items


def get_work_item(conn: sqlite3.Connection, work_item_id: int) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT w.*,
               m.code AS milestone_code, m.title AS milestone_title,
               o.display_name AS owner_role_name, o.marvel_identity AS owner_marvel,
               o.slug AS owner_role_slug, o.responsibilities AS owner_responsibilities,
               o.boundaries AS owner_boundaries, o.prohibited_actions AS owner_prohibited,
               o.execution_capability AS owner_capability,
               rev.display_name AS reviewer_role_name, rev.marvel_identity AS reviewer_marvel,
               rev.slug AS reviewer_role_slug
        FROM work_items w
        LEFT JOIN milestones m ON m.id = w.milestone_id
        JOIN roles o ON o.id = w.owner_role_id
        LEFT JOIN roles rev ON rev.id = w.reviewer_role_id
        WHERE w.id = ?
        """,
        (work_item_id,),
    ).fetchone()
    if not row:
        raise NotFoundError(f"Work item #{work_item_id} not found.")
    item = dict(row)
    item["dependencies"] = rows_to_dicts(
        conn.execute(
            """
            SELECT d.depends_on_item_id, dep.code AS depends_on_code,
                   dep.title AS depends_on_title, dep.status AS depends_on_status
            FROM work_item_dependencies d
            JOIN work_items dep ON dep.id = d.depends_on_item_id
            WHERE d.work_item_id = ?
            """,
            (work_item_id,),
        ).fetchall()
    )
    return item


def _check_dependency_cycle(
    conn: sqlite3.Connection, work_item_id: int, depends_on_item_id: int
) -> None:
    if work_item_id == depends_on_item_id:
        raise ConflictError("A work item cannot depend on itself.")
    visited: set[int] = set()
    stack = [depends_on_item_id]
    while stack:
        curr = stack.pop()
        if curr == work_item_id:
            raise ConflictError(
                "Circular dependency detected: adding this dependency would create a cycle."
            )
        if curr in visited:
            continue
        visited.add(curr)
        next_rows = conn.execute(
            "SELECT depends_on_item_id FROM work_item_dependencies WHERE work_item_id = ?",
            (curr,),
        ).fetchall()
        for r in next_rows:
            stack.append(int(r["depends_on_item_id"]))


def create_work_item(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    actor: ActorContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Create a work item via Sirfaraz assignment contract with strict reviewer independence."""
    project = get_project(conn, project_id)
    enforce_project_not_halted(project["operational_control"], "create work item")
    require_commander_or_owner(actor, "assign and create work item")

    title = str(payload.get("title", "")).strip()
    objective = str(payload.get("objective", "")).strip()
    acceptance_criteria = str(payload.get("acceptance_criteria", "")).strip()
    if not title or not objective or not acceptance_criteria:
        raise ValidationError("title, objective, and acceptance_criteria are required (docs/02 §4).")

    owner_role_id = payload.get("owner_role_id")
    if owner_role_id in (None, ""):
        raise ValidationError("Every work item must have one accountable owner_role_id (docs/02 §7).")
    owner_role_id = int(owner_role_id)
    owner_role = get_role_by_id(conn, owner_role_id)

    reviewer_role_id = payload.get("reviewer_role_id")
    if reviewer_role_id not in (None, ""):
        reviewer_role_id = int(reviewer_role_id)
        get_role_by_id(conn, reviewer_role_id)
    else:
        reviewer_role_id = None

    enforce_independent_reviewer(owner_role_id, reviewer_role_id, f"work item '{title}'")

    priority = str(payload.get("priority", "medium")).strip().lower()
    risk_level = str(payload.get("risk_level", "medium")).strip().lower()
    status = str(payload.get("status", "Planned")).strip()
    if priority not in PRIORITIES:
        raise ValidationError(f"Invalid priority '{priority}'.")
    if risk_level not in RISK_LEVELS:
        raise ValidationError(f"Invalid risk_level '{risk_level}'.")
    if status not in STATUS_VOCABULARY:
        raise ValidationError(f"Invalid status '{status}'.")

    milestone_id = payload.get("milestone_id")
    milestone_id = int(milestone_id) if milestone_id not in (None, "") else None

    count = conn.execute(
        "SELECT COUNT(*) AS c FROM work_items WHERE project_id = ?", (project_id,)
    ).fetchone()["c"]
    code = str(payload.get("code", "")).strip() or f"WI-{count + 1:03d}"
    now = utc_now()

    dep_ids = [int(d) for d in payload.get("depends_on_ids", []) if str(d).strip()]

    with transaction(conn):
        cur = conn.execute(
            """
            INSERT INTO work_items (
                project_id, milestone_id, code, title, objective, rationale, scope,
                exclusions, required_inputs, owner_role_id, reviewer_role_id,
                priority, status, acceptance_criteria, risk_level, expected_artifacts,
                evidence_summary, estimate_hours, assignment_rationale, allowed_context,
                prohibited_decisions, escalation_trigger, assigned_by, created_at, updated_at
            ) VALUES (
                ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?, ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?, ?, ?, ?
            )
            """,
            (
                project_id,
                milestone_id,
                code,
                title,
                objective,
                str(payload.get("rationale", "")).strip(),
                str(payload.get("scope", "")).strip(),
                str(payload.get("exclusions", "")).strip(),
                str(payload.get("required_inputs", "")).strip(),
                owner_role_id,
                reviewer_role_id,
                priority,
                status,
                acceptance_criteria,
                risk_level,
                str(payload.get("expected_artifacts", "")).strip(),
                str(payload.get("evidence_summary", "")).strip(),
                float(payload.get("estimate_hours", 0) or 0),
                str(payload.get("assignment_rationale", f"Assigned to {owner_role['display_name']} for domain expertise.")).strip(),
                str(payload.get("allowed_context", "Approved project brief, requirements, and linked upstream artifacts.")).strip(),
                str(payload.get("prohibited_decisions", "Do not alter approved scope, bypass Sirfaraz, commit external spend, or self-approve.")).strip(),
                str(payload.get("escalation_trigger", "Escalate to Sirfaraz on ambiguity, blocker, timeout, or safety violation.")).strip(),
                actor.actor_name,
                now,
                now,
            ),
        )
        wid = int(cur.lastrowid)

        for dep_id in dep_ids:
            dep_item = get_work_item(conn, dep_id)
            if dep_item["project_id"] != project_id:
                raise ValidationError("Dependencies must belong to the same project.")
            _check_dependency_cycle(conn, wid, dep_id)
            conn.execute(
                "INSERT INTO work_item_dependencies (work_item_id, depends_on_item_id, created_at) VALUES (?, ?, ?)",
                (wid, dep_id, now),
            )

        record_audit(
            conn,
            actor=actor,
            entity_type="work_item",
            entity_id=wid,
            project_id=project_id,
            action="create_and_assign_work_item",
            reason=f"{actor.actor_name} assigned {code} to {owner_role['display_name']}",
            details={
                "code": code,
                "owner_role_id": owner_role_id,
                "reviewer_role_id": reviewer_role_id,
                "status": status,
                "dependencies": dep_ids,
            },
        )
    return get_work_item(conn, wid)


def add_work_item_dependency(
    conn: sqlite3.Connection,
    *,
    work_item_id: int,
    depends_on_item_id: int,
    actor: ActorContext,
) -> dict[str, Any]:
    item = get_work_item(conn, work_item_id)
    dep = get_work_item(conn, depends_on_item_id)
    project = get_project(conn, item["project_id"])
    enforce_project_not_halted(project["operational_control"], "add dependency")
    require_commander_or_owner(actor, "manage work item dependencies")
    if item["project_id"] != dep["project_id"]:
        raise ValidationError("Dependencies must belong to the same project.")
    _check_dependency_cycle(conn, work_item_id, depends_on_item_id)

    now = utc_now()
    with transaction(conn):
        try:
            conn.execute(
                "INSERT INTO work_item_dependencies (work_item_id, depends_on_item_id, created_at) VALUES (?, ?, ?)",
                (work_item_id, depends_on_item_id, now),
            )
        except sqlite3.IntegrityError as exc:
            raise ConflictError("Dependency already exists.") from exc
        record_audit(
            conn,
            actor=actor,
            entity_type="work_item",
            entity_id=work_item_id,
            project_id=item["project_id"],
            action="add_dependency",
            reason=f"{item['code']} now depends on {dep['code']}",
        )
    return get_work_item(conn, work_item_id)


def transition_work_item_status(
    conn: sqlite3.Connection,
    *,
    work_item_id: int,
    actor: ActorContext,
    new_status: str,
    reason: str,
    evidence_summary: str | None = None,
) -> dict[str, Any]:
    """Transition a work item through MYXMEN's controlled 17-state vocabulary."""
    item = get_work_item(conn, work_item_id)
    project = get_project(conn, item["project_id"])
    enforce_project_not_halted(project["operational_control"], "transition work item status")

    enforce_status_transition(
        item["status"],
        new_status,
        reason,
        actor=actor,
        entity_label=f"work item {item['code']}",
    )

    # Enforce no completion claim without evidence (docs/02 §7, docs/06 §12)
    if new_status in {"Verified", "Delivered", "Accepted"}:
        final_ev = (evidence_summary if evidence_summary is not None else item["evidence_summary"]).strip()
        art_count = conn.execute(
            "SELECT COUNT(*) AS c FROM artifacts WHERE work_item_id = ?", (work_item_id,)
        ).fetchone()["c"]
        if not final_ev and art_count == 0:
            raise ValidationError(
                f"Cannot transition {item['code']} to '{new_status}' without recorded evidence "
                "or a linked artifact (Principle 7: No completion claim without evidence)."
            )

    # Warn/block starting work if unresolved blocking dependencies remain
    if new_status == "In Progress":
        unfinished_deps = [
            d for d in item["dependencies"]
            if d["depends_on_status"] not in {"Verified", "Ready for Release", "Released", "Delivered", "Accepted"}
        ]
        if unfinished_deps:
            codes = ", ".join(d["depends_on_code"] for d in unfinished_deps)
            raise ConflictError(
                f"Cannot start {item['code']}: prerequisite dependency item(s) not yet verified: {codes}."
            )

    now = utc_now()
    updated_ev = evidence_summary.strip() if evidence_summary is not None else item["evidence_summary"]
    with transaction(conn):
        conn.execute(
            "UPDATE work_items SET status = ?, evidence_summary = ?, updated_at = ? WHERE id = ?",
            (new_status, updated_ev, now, work_item_id),
        )
        record_audit(
            conn,
            actor=actor,
            entity_type="work_item",
            entity_id=work_item_id,
            project_id=item["project_id"],
            action="status_transition",
            reason=reason.strip(),
            details={
                "code": item["code"],
                "from": item["status"],
                "to": new_status,
            },
        )
    return get_work_item(conn, work_item_id)


def reassign_work_item(
    conn: sqlite3.Connection,
    *,
    work_item_id: int,
    actor: ActorContext,
    owner_role_id: int,
    reviewer_role_id: int | None,
    assignment_rationale: str,
) -> dict[str, Any]:
    item = get_work_item(conn, work_item_id)
    project = get_project(conn, item["project_id"])
    enforce_project_not_halted(project["operational_control"], "reassign work item")
    require_commander_or_owner(actor, "reassign work item")

    get_role_by_id(conn, owner_role_id)
    if reviewer_role_id is not None:
        get_role_by_id(conn, reviewer_role_id)
    enforce_independent_reviewer(owner_role_id, reviewer_role_id, f"work item {item['code']}")

    now = utc_now()
    with transaction(conn):
        conn.execute(
            """
            UPDATE work_items
            SET owner_role_id = ?, reviewer_role_id = ?, assignment_rationale = ?,
                assigned_by = ?, updated_at = ?
            WHERE id = ?
            """,
            (owner_role_id, reviewer_role_id, assignment_rationale.strip(), actor.actor_name, now, work_item_id),
        )
        record_audit(
            conn,
            actor=actor,
            entity_type="work_item",
            entity_id=work_item_id,
            project_id=item["project_id"],
            action="reassign_work_item",
            reason=assignment_rationale.strip() or "Reassigned work item",
            details={"owner_role_id": owner_role_id, "reviewer_role_id": reviewer_role_id},
        )
    return get_work_item(conn, work_item_id)


def build_context_package(conn: sqlite3.Connection, work_item_id: int) -> dict[str, Any]:
    """Generate a structured Sirfaraz Context Package matching docs/11 §4 Agent Execution Contract."""
    item = get_work_item(conn, work_item_id)
    project = get_project(conn, item["project_id"])
    reqs = list_requirements(conn, project["id"])
    assumptions = list_assumptions(conn, project["id"])
    evidence = list_discovery_evidence(conn, project["id"])
    artifacts = rows_to_dicts(
        conn.execute(
            "SELECT id, title, artifact_type, version, verification_status, author_name FROM artifacts WHERE project_id = ? ORDER BY id DESC LIMIT 20",
            (project["id"],),
        ).fetchall()
    )

    package = {
        "contract_version": "myxmen.context_package.v1",
        "generated_at_utc": utc_now(),
        "company_authority": {
            "owner": "Zak (The One Above All)",
            "central_commander": "Sirfaraz (Nick Fury)",
            "reporting_rule": "Report all outputs, blockers, and escalations through Sirfaraz. Never self-approve.",
        },
        "role_identity": {
            "role_id": item["owner_role_id"],
            "display_name": item["owner_role_name"],
            "marvel_identity": item["owner_marvel"],
            "slug": item["owner_role_slug"],
            "responsibilities": item["owner_responsibilities"],
            "boundaries": item["owner_boundaries"],
            "prohibited_actions": item["owner_prohibited"],
            "declared_capability": item["owner_capability"],
        },
        "independent_reviewer": {
            "role_id": item["reviewer_role_id"],
            "display_name": item["reviewer_role_name"] or "Unassigned (Must be assigned before verification)",
            "marvel_identity": item["reviewer_marvel"] or "",
        },
        "project_context": {
            "code": project["code"],
            "title": project["title"],
            "work_type": project["work_type"],
            "operating_stage": project["operating_stage"],
            "problem_statement": project["problem_statement"],
            "desired_outcome": project["desired_outcome"],
            "scope_summary": project["scope_summary"],
            "constraints": project["constraints"],
            "exclusions": project["exclusions"],
            "data_sensitivity": project["data_sensitivity"],
        },
        "task_assignment": {
            "work_item_id": item["id"],
            "code": item["code"],
            "title": item["title"],
            "objective": item["objective"],
            "rationale": item["rationale"],
            "scope": item["scope"],
            "exclusions": item["exclusions"],
            "required_inputs": item["required_inputs"],
            "acceptance_criteria": item["acceptance_criteria"],
            "expected_artifacts": item["expected_artifacts"],
            "priority": item["priority"],
            "risk_level": item["risk_level"],
            "assignment_rationale": item["assignment_rationale"],
            "allowed_context": item["allowed_context"],
            "prohibited_decisions": item["prohibited_decisions"],
            "escalation_trigger": item["escalation_trigger"],
            "dependencies": item["dependencies"],
        },
        "approved_context_records": {
            "requirements": [
                {"code": r["code"], "type": r["req_type"], "title": r["title"], "acceptance_criteria": r["acceptance_criteria"], "status": r["status"]}
                for r in reqs
            ],
            "open_assumptions": [
                {"id": a["id"], "statement": a["statement"], "status": a["status"], "confidence": a["confidence"]}
                for a in assumptions
            ],
            "discovery_evidence": [
                {"id": e["id"], "title": e["title"], "epistemic_type": e["epistemic_type"], "summary": e["summary"]}
                for e in evidence
            ],
            "existing_artifacts": artifacts,
        },
        "expected_output_contract": {
            "required_fields": [
                "work_performed",
                "artifacts_produced",
                "sources_and_evidence",
                "decisions_requested",
                "assumptions_and_uncertainty",
                "risks_and_blockers",
                "checks_performed",
                "suggested_next_action",
            ]
        },
    }
    return package


def render_context_package_markdown(pkg: dict[str, Any]) -> str:
    t = pkg["task_assignment"]
    r = pkg["role_identity"]
    p = pkg["project_context"]
    lines = [
        f"# MYXMEN Specialist Context Package — {t['code']}: {t['title']}",
        "",
        f"- **Assigned Role:** {r['display_name']} ({r['marvel_identity']})",
        f"- **Reporting Authority:** {pkg['company_authority']['central_commander']} (under Owner {pkg['company_authority']['owner']})",
        f"- **Independent Reviewer:** {pkg['independent_reviewer']['display_name']}",
        f"- **Project:** {p['code']} — {p['title']} (Stage: {p['operating_stage']}, Sensitivity: {p['data_sensitivity']})",
        "",
        "## Task Objective & Acceptance Criteria",
        f"- **Objective:** {t['objective']}",
        f"- **Acceptance Criteria:** {t['acceptance_criteria']}",
        f"- **Expected Artifacts:** {t['expected_artifacts'] or 'Structured summary & verifiable evidence'}",
        f"- **Scope:** {t['scope'] or p['scope_summary'] or 'Per project brief'}",
        f"- **Exclusions:** {t['exclusions'] or p['exclusions'] or 'None specified'}",
        "",
        "## Boundaries & Escalation",
        f"- **Prohibited Decisions:** {t['prohibited_decisions']}",
        f"- **Escalation Path:** {t['escalation_trigger']}",
        "",
        "## Required Output Sections (docs/11 §4)",
        "1. Work performed",
        "2. Artifacts produced",
        "3. Sources and evidence",
        "4. Decisions requested",
        "5. Assumptions and uncertainty",
        "6. Risks and blockers",
        "7. Tests or checks performed",
        "8. Suggested next action",
    ]
    return "\n".join(lines)
