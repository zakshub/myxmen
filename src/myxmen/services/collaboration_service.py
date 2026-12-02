"""Human collaboration, meetings, decision confirmation, action conversion, and local inbox service."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from myxmen.adapters.comms import is_valid_comms_adapter, list_comms_adapters
from myxmen.db.connection import rows_to_dicts, transaction
from myxmen.domain.constants import MEETING_JUSTIFICATIONS, MEETING_NOTES_PROVENANCE
from myxmen.domain.governance import (
    ActorContext,
    enforce_project_not_halted,
    require_commander_or_owner,
    require_owner,
)
from myxmen.errors import ConflictError, NotFoundError, ValidationError
from myxmen.services.audit_service import record_audit, utc_now
from myxmen.services.org_service import get_role_by_id
from myxmen.services.project_service import get_project
from myxmen.services.work_service import create_work_item


def _hydrate_meeting(conn: sqlite3.Connection, row: dict[str, Any]) -> dict[str, Any]:
    try:
        row["participants"] = json.loads(row["participants_json"])
    except json.JSONDecodeError:
        row["participants"] = []
    row["actions"] = rows_to_dicts(
        conn.execute(
            """
            SELECT a.*, r.display_name AS owner_role_name, w.code AS converted_work_item_code
            FROM meeting_actions a
            JOIN roles r ON r.id = a.owner_role_id
            LEFT JOIN work_items w ON w.id = a.converted_work_item_id
            WHERE a.meeting_id = ?
            ORDER BY a.id ASC
            """,
            (row["id"],),
        ).fetchall()
    )
    return row


def list_meetings(
    conn: sqlite3.Connection,
    *,
    project_id: int | None = None,
) -> list[dict[str, Any]]:
    sql = """
        SELECT m.*, p.code AS project_code, p.title AS project_title
        FROM meetings m
        JOIN projects p ON p.id = m.project_id
    """
    params: list[Any] = []
    if project_id is not None:
        sql += " WHERE m.project_id = ?"
        params.append(project_id)
    sql += " ORDER BY m.id DESC"
    return [_hydrate_meeting(conn, dict(r)) for r in conn.execute(sql, params).fetchall()]


def get_meeting(conn: sqlite3.Connection, meeting_id: int) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT m.*, p.code AS project_code, p.title AS project_title
        FROM meetings m
        JOIN projects p ON p.id = m.project_id
        WHERE m.id = ?
        """,
        (meeting_id,),
    ).fetchone()
    if not row:
        raise NotFoundError(f"Meeting #{meeting_id} not found.")
    return _hydrate_meeting(conn, dict(row))


def create_meeting(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    actor: ActorContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Create a justified human meeting record with agenda and participant authority (docs/07 §2-4)."""
    project = get_project(conn, project_id)
    enforce_project_not_halted(project["operational_control"], "schedule meeting")

    title = str(payload.get("title", "")).strip()
    justification_type = str(payload.get("justification_type", "")).strip().lower()
    purpose = str(payload.get("purpose", "")).strip()
    agenda = str(payload.get("agenda", "")).strip()
    scheduled_at = str(payload.get("scheduled_at", "")).strip() or utc_now()
    timezone_str = str(payload.get("timezone", "UTC")).strip() or "UTC"
    channel_adapter = str(payload.get("channel_adapter", "local_inbox")).strip() or "local_inbox"

    if not title or not purpose or not agenda:
        raise ValidationError("title, purpose, and agenda are required (docs/07 §4).")
    if justification_type not in MEETING_JUSTIFICATIONS:
        raise ValidationError(
            f"justification_type is required and must be one of {MEETING_JUSTIFICATIONS} (docs/07 §2)."
        )
    if not is_valid_comms_adapter(channel_adapter):
        raise ValidationError(f"Unknown channel_adapter '{channel_adapter}'.")
    if channel_adapter != "local_inbox":
        # Never claim external calendar/messaging invite was sent
        channel_adapter = "local_inbox"

    participants = payload.get("participants", [])
    if isinstance(participants, str):
        participants = [
            {"name": line.strip(), "authority": "participant"}
            for line in participants.splitlines()
            if line.strip()
        ]
    if not participants:
        participants = [
            {"name": "Zak", "role": "Owner", "authority": "final_decision"},
            {"name": "Sirfaraz", "role": "Central Commander", "authority": "operational_commander"},
        ]

    count = conn.execute(
        "SELECT COUNT(*) AS c FROM meetings WHERE project_id = ?", (project_id,)
    ).fetchone()["c"]
    code = str(payload.get("code", "")).strip() or f"MTG-{count + 1:03d}"
    now = utc_now()

    with transaction(conn):
        cur = conn.execute(
            """
            INSERT INTO meetings (
                project_id, code, title, justification_type, purpose, scheduled_at,
                timezone, channel_adapter, participants_json, agenda, relevant_docs,
                notes_provenance, status, created_by, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'human_notes', 'scheduled', ?, ?, ?)
            """,
            (
                project_id,
                code,
                title,
                justification_type,
                purpose,
                scheduled_at,
                timezone_str,
                channel_adapter,
                json.dumps(participants, ensure_ascii=False),
                agenda,
                str(payload.get("relevant_docs", "")).strip(),
                actor.actor_name,
                now,
                now,
            ),
        )
        mid = int(cur.lastrowid)
        conn.execute(
            """
            INSERT INTO inbox_messages (
                project_id, adapter_name, direction, sender, recipient, subject, body, created_at
            ) VALUES (?, 'local_inbox', 'outbound_briefing', ?, 'Zak', ?, ?, ?)
            """,
            (
                project_id,
                actor.actor_name,
                f"Meeting Scheduled [{project['code']} {code}]: {title}",
                f"Justification: {justification_type}\nPurpose: {purpose}\nAgenda:\n{agenda}",
                now,
            ),
        )
        record_audit(
            conn,
            actor=actor,
            entity_type="meeting",
            entity_id=mid,
            project_id=project_id,
            action="create_meeting",
            reason=f"Scheduled {code}: {title} ({justification_type})",
        )
    return get_meeting(conn, mid)


def record_meeting_notes(
    conn: sqlite3.Connection,
    *,
    meeting_id: int,
    actor: ActorContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Capture meeting notes, decisions, objections, unresolved questions with explicit provenance."""
    meeting = get_meeting(conn, meeting_id)
    notes_provenance = str(payload.get("notes_provenance", meeting["notes_provenance"])).strip()
    if notes_provenance not in MEETING_NOTES_PROVENANCE:
        raise ValidationError(f"notes_provenance must be one of {MEETING_NOTES_PROVENANCE}.")
    if notes_provenance == "participant_confirmed_minutes" and not actor.is_owner:
        raise ValidationError("Only confirmed human minutes may carry 'participant_confirmed_minutes' provenance.")

    now = utc_now()
    with transaction(conn):
        conn.execute(
            """
            UPDATE meetings SET
                discussion_summary = ?,
                notes_provenance = ?,
                decisions_summary = ?,
                unresolved_questions = ?,
                risks_objections = ?,
                status = CASE WHEN status = 'scheduled' THEN 'held' ELSE status END,
                updated_at = ?
            WHERE id = ?
            """,
            (
                str(payload.get("discussion_summary", meeting["discussion_summary"])).strip(),
                notes_provenance,
                str(payload.get("decisions_summary", meeting["decisions_summary"])).strip(),
                str(payload.get("unresolved_questions", meeting["unresolved_questions"])).strip(),
                str(payload.get("risks_objections", meeting["risks_objections"])).strip(),
                now,
                meeting_id,
            ),
        )
        record_audit(
            conn,
            actor=actor,
            entity_type="meeting",
            entity_id=meeting_id,
            project_id=meeting["project_id"],
            action="record_meeting_notes",
            reason=f"Updated notes on {meeting['code']} (provenance: {notes_provenance})",
        )
    return get_meeting(conn, meeting_id)


def confirm_meeting_decisions(
    conn: sqlite3.Connection,
    *,
    meeting_id: int,
    actor: ActorContext,
    confirmation_notes: str,
) -> dict[str, Any]:
    """Explicit human confirmation of material meeting decisions by Zak (docs/07 §3 & Milestone 4)."""
    require_owner(actor, "confirm material meeting decisions")
    meeting = get_meeting(conn, meeting_id)
    if not meeting["discussion_summary"].strip() and not meeting["decisions_summary"].strip():
        raise ValidationError("Record meeting notes or decisions summary before confirming.")

    now = utc_now()
    with transaction(conn):
        conn.execute(
            """
            UPDATE meetings
            SET status = 'confirmed',
                notes_provenance = 'participant_confirmed_minutes',
                confirmed_by = ?,
                confirmed_at = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (actor.actor_name, now, now, meeting_id),
        )
        record_audit(
            conn,
            actor=actor,
            entity_type="meeting",
            entity_id=meeting_id,
            project_id=meeting["project_id"],
            action="confirm_meeting_decisions",
            reason=confirmation_notes.strip() or f"{actor.actor_name} confirmed material decisions from {meeting['code']}",
        )
    return get_meeting(conn, meeting_id)


def add_meeting_action(
    conn: sqlite3.Connection,
    *,
    meeting_id: int,
    actor: ActorContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    meeting = get_meeting(conn, meeting_id)
    title = str(payload.get("title", "")).strip()
    owner_role_id = payload.get("owner_role_id")
    if not title or owner_role_id in (None, ""):
        raise ValidationError("Action item title and one accountable owner_role_id are required (docs/07 §3).")
    owner_role_id = int(owner_role_id)
    get_role_by_id(conn, owner_role_id)

    now = utc_now()
    with transaction(conn):
        cur = conn.execute(
            """
            INSERT INTO meeting_actions (
                meeting_id, project_id, title, description, owner_role_id, due_date, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'open', ?)
            """,
            (
                meeting_id,
                meeting["project_id"],
                title,
                str(payload.get("description", "")).strip(),
                owner_role_id,
                str(payload.get("due_date", "")).strip(),
                now,
            ),
        )
        aid = int(cur.lastrowid)
        record_audit(
            conn,
            actor=actor,
            entity_type="meeting_action",
            entity_id=aid,
            project_id=meeting["project_id"],
            action="add_meeting_action",
            reason=f"Added action item '{title}' to {meeting['code']}",
        )
    return get_meeting(conn, meeting_id)


def convert_action_to_work_item(
    conn: sqlite3.Connection,
    *,
    action_id: int,
    actor: ActorContext,
    reviewer_role_id: int | None = None,
    milestone_id: int | None = None,
) -> dict[str, Any]:
    """Convert a meeting action item directly into a tracked, assigned MYXMEN work item."""
    require_commander_or_owner(actor, "convert meeting action item into assigned work item")
    row = conn.execute("SELECT * FROM meeting_actions WHERE id = ?", (action_id,)).fetchone()
    if not row:
        raise NotFoundError(f"Meeting action #{action_id} not found.")
    act = dict(row)
    if act["converted_work_item_id"] is not None:
        raise ConflictError("This meeting action has already been converted into a work item.")

    meeting = get_meeting(conn, act["meeting_id"])
    wi = create_work_item(
        conn,
        project_id=act["project_id"],
        actor=actor,
        payload={
            "milestone_id": milestone_id,
            "title": act["title"],
            "objective": act["description"] or f"Execute action item from {meeting['code']}: {act['title']}",
            "rationale": f"Converted from confirmed/recorded action item in meeting {meeting['code']} ({meeting['title']}).",
            "owner_role_id": act["owner_role_id"],
            "reviewer_role_id": reviewer_role_id,
            "priority": "high",
            "status": "Ready",
            "acceptance_criteria": f"Action item '{act['title']}' completed with traceable evidence linked back to {meeting['code']}.",
            "assignment_rationale": f"Converted from meeting {meeting['code']} action owner.",
        },
    )
    with transaction(conn):
        conn.execute(
            "UPDATE meeting_actions SET status = 'converted', converted_work_item_id = ? WHERE id = ?",
            (wi["id"], action_id),
        )
        record_audit(
            conn,
            actor=actor,
            entity_type="meeting_action",
            entity_id=action_id,
            project_id=act["project_id"],
            action="convert_action_to_work_item",
            reason=f"Converted meeting action #{action_id} into work item {wi['code']}",
            details={"work_item_id": wi["id"], "work_item_code": wi["code"]},
        )
    return {"action_id": action_id, "work_item": wi, "meeting": get_meeting(conn, act["meeting_id"])}


def list_inbox_messages(conn: sqlite3.Connection, limit: int = 50) -> list[dict[str, Any]]:
    return rows_to_dicts(
        conn.execute(
            """
            SELECT i.*, p.code AS project_code
            FROM inbox_messages i
            LEFT JOIN projects p ON p.id = i.project_id
            ORDER BY i.id DESC
            LIMIT ?
            """,
            (max(1, min(200, limit)),),
        ).fetchall()
    )


def mark_inbox_read(conn: sqlite3.Connection, message_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM inbox_messages WHERE id = ?", (message_id,)).fetchone()
    if not row:
        raise NotFoundError(f"Inbox message #{message_id} not found.")
    with transaction(conn):
        conn.execute("UPDATE inbox_messages SET is_read = 1 WHERE id = ?", (message_id,))
    return dict(conn.execute("SELECT * FROM inbox_messages WHERE id = ?", (message_id,)).fetchone())


def get_collaboration_status(conn: sqlite3.Connection) -> dict[str, Any]:
    return {
        "adapters": list_comms_adapters(),
        "inbox": list_inbox_messages(conn, limit=30),
    }
