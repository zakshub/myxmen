"""Specialist workflow orchestration, execution, submission, independent review, retry, and escalation."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from myxmen.adapters.specialist_engine import (
    run_deterministic_local_analyzer,
    run_mock_specialist_drill,
    run_openai_compatible_adapter,
)
from myxmen.config import Settings
from myxmen.db.connection import rows_to_dicts, transaction
from myxmen.domain.constants import EXECUTION_MODES
from myxmen.domain.governance import (
    ActorContext,
    enforce_independent_reviewer,
    enforce_project_not_halted,
    require_commander_or_owner,
)
from myxmen.errors import GovernanceBlockedError, NotFoundError, ValidationError
from myxmen.services.audit_service import record_audit, sha256_text, utc_now
from myxmen.services.org_service import get_role_by_id
from myxmen.services.project_service import get_project
from myxmen.services.work_service import build_context_package, get_work_item


def _hydrate_run(row: dict[str, Any]) -> dict[str, Any]:
    try:
        row["context_package"] = json.loads(row["context_package_json"])
    except json.JSONDecodeError:
        row["context_package"] = {}
    try:
        row["output"] = json.loads(row["output_json"])
    except json.JSONDecodeError:
        row["output"] = {}
    return row


def list_specialist_runs(
    conn: sqlite3.Connection,
    *,
    project_id: int | None = None,
    work_item_id: int | None = None,
) -> list[dict[str, Any]]:
    sql = """
        SELECT s.*, w.code AS work_item_code, w.title AS work_item_title,
               r.display_name AS role_name, r.marvel_identity AS role_marvel, r.slug AS role_slug,
               rev.display_name AS reviewer_role_name, rev.marvel_identity AS reviewer_marvel
        FROM specialist_runs s
        JOIN work_items w ON w.id = s.work_item_id
        JOIN roles r ON r.id = s.role_id
        LEFT JOIN roles rev ON rev.id = s.reviewer_role_id
        WHERE 1=1
    """
    params: list[Any] = []
    if project_id is not None:
        sql += " AND s.project_id = ?"
        params.append(project_id)
    if work_item_id is not None:
        sql += " AND s.work_item_id = ?"
        params.append(work_item_id)
    sql += " ORDER BY s.id DESC"
    return [_hydrate_run(r) for r in rows_to_dicts(conn.execute(sql, params).fetchall())]


def get_specialist_run(conn: sqlite3.Connection, run_id: int) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT s.*, w.code AS work_item_code, w.title AS work_item_title,
               r.display_name AS role_name, r.marvel_identity AS role_marvel, r.slug AS role_slug,
               rev.display_name AS reviewer_role_name, rev.marvel_identity AS reviewer_marvel
        FROM specialist_runs s
        JOIN work_items w ON w.id = s.work_item_id
        JOIN roles r ON r.id = s.role_id
        LEFT JOIN roles rev ON rev.id = s.reviewer_role_id
        WHERE s.id = ?
        """,
        (run_id,),
    ).fetchone()
    if not row:
        raise NotFoundError(f"Specialist run #{run_id} not found.")
    return _hydrate_run(dict(row))


def start_specialist_run(
    conn: sqlite3.Connection,
    *,
    settings: Settings,
    work_item_id: int,
    actor: ActorContext,
    execution_mode: str = "manual",
    simulate_outcome: str = "success",
) -> dict[str, Any]:
    """Start a Sirfaraz-controlled specialist run with explicit execution mode provenance."""
    require_commander_or_owner(actor, "dispatch a specialist run")
    if execution_mode not in EXECUTION_MODES:
        raise ValidationError(f"execution_mode must be one of {EXECUTION_MODES}.")

    item = get_work_item(conn, work_item_id)
    project = get_project(conn, item["project_id"])
    enforce_project_not_halted(project["operational_control"], "dispatch specialist run")

    enforce_independent_reviewer(item["owner_role_id"], item["reviewer_role_id"], f"specialist run for {item['code']}")

    pkg = build_context_package(conn, work_item_id)
    prev_attempt = conn.execute(
        "SELECT COALESCE(MAX(attempt_number), 0) AS ma FROM specialist_runs WHERE work_item_id = ?",
        (work_item_id,),
    ).fetchone()["ma"]
    attempt = int(prev_attempt) + 1
    now = utc_now()

    status = "packaged"
    output: dict[str, Any] = {}
    failure_reason = ""
    create_auto_artifact = False

    if execution_mode == "manual":
        status = "packaged"
        output = {
            "execution_disclaimer": "MANUAL HUMAN-OPERATED WORKFLOW — Awaiting structured specialist submission.",
        }
    elif execution_mode == "deterministic_local":
        output = run_deterministic_local_analyzer(
            conn,
            role_slug=item["owner_role_slug"],
            project_id=project["id"],
            work_item=item,
            context_package=pkg,
        )
        status = "submitted"
        create_auto_artifact = True
    elif execution_mode == "mock_demo":
        status, output, failure_reason = run_mock_specialist_drill(
            work_item=item, simulate_outcome=simulate_outcome
        )
        create_auto_artifact = status == "submitted"
    elif execution_mode == "openai_compatible":
        try:
            output = run_openai_compatible_adapter(settings, context_package=pkg)
            status = "submitted"
            create_auto_artifact = True
        except TimeoutError as exc:
            status = "timed_out"
            failure_reason = str(exc)
        except Exception as exc:
            status = "failed"
            failure_reason = str(exc)

    with transaction(conn):
        cur = conn.execute(
            """
            INSERT INTO specialist_runs (
                project_id, work_item_id, role_id, reviewer_role_id, execution_mode,
                attempt_number, status, context_package_json, output_json,
                failure_reason, started_by, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project["id"],
                work_item_id,
                item["owner_role_id"],
                item["reviewer_role_id"],
                execution_mode,
                attempt,
                status,
                json.dumps(pkg, ensure_ascii=False),
                json.dumps(output, ensure_ascii=False),
                failure_reason,
                actor.actor_name,
                now,
                now,
            ),
        )
        run_id = int(cur.lastrowid)

        # Update work item state coherently
        if status == "submitted":
            conn.execute(
                "UPDATE work_items SET status = 'In Review', evidence_summary = ?, updated_at = ? WHERE id = ?",
                (f"Specialist run #{run_id} ({execution_mode}) submitted for independent review.", now, work_item_id),
            )
        elif status == "packaged" and item["status"] in {"Planned", "Ready", "Changes Requested"}:
            conn.execute(
                "UPDATE work_items SET status = 'In Progress', updated_at = ? WHERE id = ?",
                (now, work_item_id),
            )

        if create_auto_artifact and output.get("artifacts_produced"):
            art_title = str(output["artifacts_produced"][0])
            art_content = json.dumps(output, indent=2, ensure_ascii=False)
            prev_ver = conn.execute(
                "SELECT MAX(version) AS mv FROM artifacts WHERE project_id = ? AND title = ?",
                (project["id"], art_title),
            ).fetchone()["mv"]
            conn.execute(
                """
                INSERT INTO artifacts (
                    project_id, work_item_id, specialist_run_id, title, artifact_type,
                    version, location_or_uri, content, content_sha256, author_role_id,
                    author_name, verification_status, sensitivity, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'unverified', ?, ?)
                """,
                (
                    project["id"],
                    work_item_id,
                    run_id,
                    art_title,
                    f"specialist_output_{execution_mode}",
                    int(prev_ver or 0) + 1,
                    f"myxmen://run/{run_id}",
                    art_content,
                    sha256_text(art_content),
                    item["owner_role_id"],
                    item["owner_role_name"],
                    project["data_sensitivity"],
                    now,
                ),
            )

        record_audit(
            conn,
            actor=actor,
            entity_type="specialist_run",
            entity_id=run_id,
            project_id=project["id"],
            action="start_specialist_run",
            reason=f"Run #{run_id} attempt {attempt} ({execution_mode}) -> {status}",
            details={
                "work_item_code": item["code"],
                "role": item["owner_role_name"],
                "execution_mode": execution_mode,
                "status": status,
                "attempt": attempt,
            },
        )
    return get_specialist_run(conn, run_id)


def submit_manual_specialist_output(
    conn: sqlite3.Connection,
    *,
    run_id: int,
    actor: ActorContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Submit structured specialist output per docs/11 §4 Agent Execution Contract."""
    run = get_specialist_run(conn, run_id)
    project = get_project(conn, run["project_id"])
    enforce_project_not_halted(project["operational_control"], "submit specialist output")

    work_performed = str(payload.get("work_performed", "")).strip()
    if not work_performed:
        raise ValidationError("work_performed is required when submitting specialist output.")

    def _as_list(val: Any) -> list[str]:
        if isinstance(val, list):
            return [str(x).strip() for x in val if str(x).strip()]
        if isinstance(val, str):
            return [x.strip() for x in val.splitlines() if x.strip()]
        return []

    output = {
        "execution_disclaimer": "MANUAL HUMAN-OPERATED SUBMISSION (Explicitly recorded by human operator).",
        "work_performed": work_performed,
        "artifacts_produced": _as_list(payload.get("artifacts_produced")),
        "sources_and_evidence": _as_list(payload.get("sources_and_evidence")),
        "decisions_requested": _as_list(payload.get("decisions_requested")),
        "assumptions_and_uncertainty": _as_list(payload.get("assumptions_and_uncertainty")),
        "risks_and_blockers": _as_list(payload.get("risks_and_blockers")),
        "checks_performed": _as_list(payload.get("checks_performed")),
        "suggested_next_action": str(payload.get("suggested_next_action", "")).strip(),
    }
    now = utc_now()
    with transaction(conn):
        conn.execute(
            "UPDATE specialist_runs SET status = 'submitted', output_json = ?, updated_at = ? WHERE id = ?",
            (json.dumps(output, ensure_ascii=False), now, run_id),
        )
        conn.execute(
            "UPDATE work_items SET status = 'In Review', evidence_summary = ?, updated_at = ? WHERE id = ?",
            (f"Manual specialist output submitted on run #{run_id}.", now, run["work_item_id"]),
        )
        # Create linked artifact so evidence is inspectable
        art_title = (
            output["artifacts_produced"][0]
            if output["artifacts_produced"]
            else f"Manual Output — {run['work_item_code']} (Run #{run_id})"
        )
        art_body = json.dumps(output, indent=2, ensure_ascii=False)
        prev_ver = conn.execute(
            "SELECT MAX(version) AS mv FROM artifacts WHERE project_id = ? AND title = ?",
            (project["id"], art_title),
        ).fetchone()["mv"]
        conn.execute(
            """
            INSERT INTO artifacts (
                project_id, work_item_id, specialist_run_id, title, artifact_type,
                version, location_or_uri, content, content_sha256, author_role_id,
                author_name, verification_status, sensitivity, created_at
            ) VALUES (?, ?, ?, ?, 'specialist_output_manual', ?, ?, ?, ?, ?, ?, 'unverified', ?, ?)
            """,
            (
                project["id"],
                run["work_item_id"],
                run_id,
                art_title,
                int(prev_ver or 0) + 1,
                f"myxmen://run/{run_id}",
                art_body,
                sha256_text(art_body),
                run["role_id"],
                run["role_name"],
                project["data_sensitivity"],
                now,
            ),
        )
        record_audit(
            conn,
            actor=actor,
            entity_type="specialist_run",
            entity_id=run_id,
            project_id=project["id"],
            action="submit_specialist_output",
            reason=f"Submitted structured output for {run['work_item_code']}",
        )
    return get_specialist_run(conn, run_id)


def review_specialist_run(
    conn: sqlite3.Connection,
    *,
    run_id: int,
    actor: ActorContext,
    verdict: str,
    review_notes: str,
    reviewer_role_id: int | None = None,
) -> dict[str, Any]:
    """Perform independent review of a submitted specialist run (enforcing reviewer != specialist)."""
    run = get_specialist_run(conn, run_id)
    project = get_project(conn, run["project_id"])
    enforce_project_not_halted(project["operational_control"], "review specialist output")

    if run["status"] not in {"submitted", "in_review"}:
        raise GovernanceBlockedError(
            f"Run #{run_id} is in status '{run['status']}' and must be 'submitted' or 'in_review' to review."
        )
    if verdict not in {"approved", "changes_requested"}:
        raise ValidationError("verdict must be 'approved' or 'changes_requested'.")
    if not review_notes or not review_notes.strip():
        raise ValidationError("Independent review notes are required.")

    effective_reviewer_id = reviewer_role_id if reviewer_role_id is not None else run["reviewer_role_id"]
    if effective_reviewer_id is None:
        raise ValidationError(
            "An independent reviewer_role_id (different from the producing specialist) is required before review sign-off."
        )
    get_role_by_id(conn, int(effective_reviewer_id))
    enforce_independent_reviewer(run["role_id"], int(effective_reviewer_id), f"review of specialist run #{run_id}")

    now = utc_now()
    with transaction(conn):
        conn.execute(
            """
            UPDATE specialist_runs
            SET status = ?, reviewer_role_id = ?, review_notes = ?, reviewed_by = ?, updated_at = ?
            WHERE id = ?
            """,
            (verdict, int(effective_reviewer_id), review_notes.strip(), actor.actor_name, now, run_id),
        )
        if verdict == "approved":
            conn.execute(
                "UPDATE work_items SET status = 'Verified', reviewer_role_id = ?, updated_at = ? WHERE id = ?",
                (int(effective_reviewer_id), now, run["work_item_id"]),
            )
            conn.execute(
                "UPDATE artifacts SET verification_status = 'verified' WHERE specialist_run_id = ?",
                (run_id,),
            )
        else:
            conn.execute(
                "UPDATE work_items SET status = 'Changes Requested', reviewer_role_id = ?, updated_at = ? WHERE id = ?",
                (int(effective_reviewer_id), now, run["work_item_id"]),
            )
            conn.execute(
                "UPDATE artifacts SET verification_status = 'rejected' WHERE specialist_run_id = ?",
                (run_id,),
            )
        record_audit(
            conn,
            actor=actor,
            entity_type="specialist_run",
            entity_id=run_id,
            project_id=project["id"],
            action=f"independent_review_{verdict}",
            reason=review_notes.strip(),
            details={
                "work_item_code": run["work_item_code"],
                "reviewer_role_id": int(effective_reviewer_id),
                "verdict": verdict,
            },
        )
    return get_specialist_run(conn, run_id)


def escalate_or_block_run(
    conn: sqlite3.Connection,
    *,
    run_id: int,
    actor: ActorContext,
    action: str,
    notes: str,
) -> dict[str, Any]:
    """Handle specialist failure, timeout, escalation to Sirfaraz, or blocked state."""
    run = get_specialist_run(conn, run_id)
    project = get_project(conn, run["project_id"])
    enforce_project_not_halted(project["operational_control"], "escalate or block run")

    if action not in {"escalate", "block"}:
        raise ValidationError("action must be 'escalate' or 'block'.")
    if not notes or not notes.strip():
        raise ValidationError("Explicit escalation or blocker notes are required.")

    new_status = "escalated" if action == "escalate" else "blocked"
    now = utc_now()
    with transaction(conn):
        conn.execute(
            "UPDATE specialist_runs SET status = ?, escalation_notes = ?, updated_at = ? WHERE id = ?",
            (new_status, notes.strip(), now, run_id),
        )
        conn.execute(
            "UPDATE work_items SET status = 'Blocked', updated_at = ? WHERE id = ?",
            (now, run["work_item_id"]),
        )
        conn.execute(
            """
            INSERT INTO inbox_messages (
                project_id, adapter_name, direction, sender, recipient, subject, body, created_at
            ) VALUES (?, 'local_inbox', 'escalation_alert', ?, 'Sirfaraz', ?, ?, ?)
            """,
            (
                project["id"],
                actor.actor_name,
                f"ESCALATION [{run['work_item_code']}]: Run #{run_id} {new_status.upper()}",
                f"Role: {run['role_name']}\nMode: {run['execution_mode']}\nNotes: {notes.strip()}",
                now,
            ),
        )
        record_audit(
            conn,
            actor=actor,
            entity_type="specialist_run",
            entity_id=run_id,
            project_id=project["id"],
            action=f"run_{new_status}",
            reason=notes.strip(),
            details={"work_item_code": run["work_item_code"]},
        )
    return get_specialist_run(conn, run_id)
