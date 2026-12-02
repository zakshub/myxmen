"""Append-only hash-chained audit trail and operational observability service."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from myxmen.db.connection import rows_to_dicts
from myxmen.domain.governance import ActorContext


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def record_audit(
    conn: sqlite3.Connection,
    *,
    actor: ActorContext,
    entity_type: str,
    entity_id: str | int,
    action: str,
    reason: str = "",
    project_id: int | None = None,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Append an immutable, hash-chained audit event."""
    now = utc_now()
    last = conn.execute(
        "SELECT event_hash FROM audit_events ORDER BY id DESC LIMIT 1"
    ).fetchone()
    prev_hash = str(last["event_hash"]) if last else "GENESIS"
    details_json = json.dumps(details or {}, sort_keys=True, ensure_ascii=False)
    hash_input = "|".join([
        prev_hash,
        now,
        actor.actor_name,
        actor.role_tier,
        entity_type,
        str(entity_id),
        str(project_id or ""),
        action,
        reason,
        details_json,
    ])
    event_hash = sha256_text(hash_input)
    cur = conn.execute(
        """
        INSERT INTO audit_events (
            timestamp_utc, actor_name, actor_tier, entity_type, entity_id,
            project_id, action, reason, details_json, prev_hash, event_hash
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            now,
            actor.actor_name,
            actor.role_tier,
            entity_type,
            str(entity_id),
            project_id,
            action,
            reason,
            details_json,
            prev_hash,
            event_hash,
        ),
    )
    row = conn.execute(
        "SELECT * FROM audit_events WHERE id = ?", (cur.lastrowid,)
    ).fetchone()
    return dict(row)


def verify_audit_chain(conn: sqlite3.Connection) -> dict[str, Any]:
    """Verify hash-chain integrity across all recorded audit events."""
    rows = conn.execute("SELECT * FROM audit_events ORDER BY id ASC").fetchall()
    prev = "GENESIS"
    for r in rows:
        expected_input = "|".join([
            prev,
            r["timestamp_utc"],
            r["actor_name"],
            r["actor_tier"],
            r["entity_type"],
            r["entity_id"],
            str(r["project_id"] or ""),
            r["action"],
            r["reason"],
            r["details_json"],
        ])
        expected_hash = sha256_text(expected_input)
        if r["prev_hash"] != prev or r["event_hash"] != expected_hash:
            return {
                "valid": False,
                "checked_events": len(rows),
                "broken_at_id": r["id"],
            }
        prev = r["event_hash"]
    return {
        "valid": True,
        "checked_events": len(rows),
        "broken_at_id": None,
    }


def list_audit_events(
    conn: sqlite3.Connection,
    *,
    project_id: int | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    capped = max(1, min(500, limit))
    if project_id is not None:
        rows = conn.execute(
            "SELECT * FROM audit_events WHERE project_id = ? ORDER BY id DESC LIMIT ?",
            (project_id, capped),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM audit_events ORDER BY id DESC LIMIT ?",
            (capped,),
        ).fetchall()
    items = rows_to_dicts(rows)
    for item in items:
        try:
            item["details"] = json.loads(item["details_json"])
        except json.JSONDecodeError:
            item["details"] = {}
    return items


def compute_company_overview(conn: sqlite3.Connection) -> dict[str, Any]:
    """Compute honest, evidence-backed company operational metrics and posture."""
    projects = rows_to_dicts(conn.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall())
    work_items = rows_to_dicts(conn.execute("SELECT * FROM work_items").fetchall())
    approvals = rows_to_dicts(conn.execute("SELECT * FROM approvals").fetchall())
    risks = rows_to_dicts(conn.execute("SELECT * FROM risks").fetchall())
    verifications = rows_to_dicts(conn.execute("SELECT * FROM verifications").fetchall())
    runs = rows_to_dicts(conn.execute("SELECT * FROM specialist_runs").fetchall())
    meetings = rows_to_dicts(conn.execute("SELECT * FROM meetings").fetchall())
    unread_inbox = conn.execute(
        "SELECT COUNT(*) AS c FROM inbox_messages WHERE is_read = 0"
    ).fetchone()["c"]

    pending_approvals = [a for a in approvals if a["status"] == "pending"]
    zak_pending = [a for a in pending_approvals if a["required_tier"] == "OWNER"]
    blocked_items = [w for w in work_items if w["status"] == "Blocked"]
    changes_requested = [w for w in work_items if w["status"] == "Changes Requested"]
    high_risks = [
        r for r in risks
        if r["impact"] in {"high", "critical"} and r["status"] not in {"closed"}
    ]
    paused_or_stopped = [
        p for p in projects if p["operational_control"] in {"paused", "stopped"}
    ]

    # Honest verification breakdown (never inflating missing checks)
    verification_counts = {
        "passed": 0,
        "failed": 0,
        "blocked": 0,
        "not_run": 0,
        "not_applicable": 0,
        "inconclusive": 0,
    }
    for v in verifications:
        if v["outcome"] in verification_counts:
            verification_counts[v["outcome"]] += 1

    # Honest specialist execution mode counts
    run_modes = {
        "manual": 0,
        "deterministic_local": 0,
        "mock_demo": 0,
        "openai_compatible": 0,
    }
    for r in runs:
        if r["execution_mode"] in run_modes:
            run_modes[r["execution_mode"]] += 1

    total_items = len(work_items)
    completed_items = sum(
        1 for w in work_items if w["status"] in {"Verified", "Ready for Release", "Released", "Delivered", "Accepted"}
    )

    return {
        "counts": {
            "projects_total": len(projects),
            "projects_active": sum(1 for p in projects if p["operational_control"] == "active"),
            "projects_paused_or_stopped": len(paused_or_stopped),
            "projects_demo": sum(1 for p in projects if p["is_demo"] == 1),
            "work_items_total": total_items,
            "work_items_completed": completed_items,
            "work_items_blocked": len(blocked_items),
            "work_items_rework": len(changes_requested),
            "approvals_pending_total": len(pending_approvals),
            "approvals_awaiting_zak": len(zak_pending),
            "high_open_risks": len(high_risks),
            "meetings_total": len(meetings),
            "meetings_unconfirmed": sum(1 for m in meetings if m["status"] in {"scheduled", "held"}),
            "specialist_runs_total": len(runs),
            "unread_inbox": unread_inbox,
        },
        "verification_breakdown": verification_counts,
        "specialist_run_modes": run_modes,
        "audit_integrity": verify_audit_chain(conn),
        "recent_audit": list_audit_events(conn, limit=15),
        "paused_or_stopped_projects": [
            {
                "id": p["id"],
                "code": p["code"],
                "title": p["title"],
                "operational_control": p["operational_control"],
                "control_reason": p["control_reason"],
                "control_actor": p["control_actor"],
            }
            for p in paused_or_stopped
        ],
    }
