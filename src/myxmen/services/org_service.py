"""Organization, departments, Marvel role registry, and command hierarchy service."""

from __future__ import annotations

import sqlite3
from typing import Any

from myxmen.db.connection import row_to_dict, rows_to_dicts, transaction
from myxmen.domain.constants import COMMANDER_ROLE_SLUG, OWNER_ROLE_SLUG
from myxmen.domain.governance import (
    ActorContext,
    enforce_hierarchy_invariants,
    require_commander_or_owner,
)
from myxmen.errors import NotFoundError, ValidationError
from myxmen.services.audit_service import record_audit, utc_now


def get_organization_tree(conn: sqlite3.Connection) -> dict[str, Any]:
    """Return the complete MYXMEN command hierarchy, departments, and roles with workload."""
    departments = rows_to_dicts(
        conn.execute("SELECT * FROM departments ORDER BY display_order ASC, id ASC").fetchall()
    )
    roles = rows_to_dicts(
        conn.execute(
            """
            SELECT r.*, d.name AS department_name, d.slug AS department_slug,
                   rep.display_name AS reports_to_name, rep.slug AS reports_to_slug,
                   (SELECT COUNT(*) FROM work_items w WHERE w.owner_role_id = r.id
                    AND w.status NOT IN ('Accepted', 'Cancelled', 'Rejected')) AS active_owned_items,
                   (SELECT COUNT(*) FROM work_items w WHERE w.reviewer_role_id = r.id
                    AND w.status IN ('In Review', 'In Progress', 'Ready')) AS active_review_items
            FROM roles r
            LEFT JOIN departments d ON d.id = r.department_id
            LEFT JOIN roles rep ON rep.id = r.reports_to_role_id
            ORDER BY
                CASE r.role_tier
                    WHEN 'OWNER' THEN 0
                    WHEN 'COMMANDER' THEN 1
                    WHEN 'OVERSIGHT' THEN 2
                    ELSE 3
                END,
                COALESCE(d.display_order, 99),
                r.id ASC
            """
        ).fetchall()
    )

    owner = next((r for r in roles if r["role_tier"] == "OWNER"), None)
    commander = next((r for r in roles if r["role_tier"] == "COMMANDER"), None)

    dept_map = {d["id"]: {**d, "roles": []} for d in departments}
    for r in roles:
        if r["department_id"] in dept_map:
            dept_map[r["department_id"]]["roles"].append(r)

    return {
        "owner": owner,
        "commander": commander,
        "hierarchy_rule": (
            "Zak (The One Above All) is the Owner and final authority. "
            "Sirfaraz (Nick Fury) is the sole central operating commander beneath Zak. "
            "All specialist roles report through Sirfaraz. Living Tribunal provides independent "
            "governance oversight without executive command authority."
        ),
        "departments": list(dept_map.values()),
        "roles": roles,
    }


def get_role_by_id(conn: sqlite3.Connection, role_id: int) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT r.*, d.name AS department_name, rep.display_name AS reports_to_name,
               rep.slug AS reports_to_slug
        FROM roles r
        LEFT JOIN departments d ON d.id = r.department_id
        LEFT JOIN roles rep ON rep.id = r.reports_to_role_id
        WHERE r.id = ?
        """,
        (role_id,),
    ).fetchone()
    if not row:
        raise NotFoundError(f"Role #{role_id} not found.")
    return dict(row)


def get_role_by_slug(conn: sqlite3.Connection, slug: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM roles WHERE slug = ?", (slug,)).fetchone()
    if not row:
        raise NotFoundError(f"Role '{slug}' not found.")
    return dict(row)


def get_commander_role(conn: sqlite3.Connection) -> dict[str, Any]:
    return get_role_by_slug(conn, COMMANDER_ROLE_SLUG)


def get_owner_role(conn: sqlite3.Connection) -> dict[str, Any]:
    return get_role_by_slug(conn, OWNER_ROLE_SLUG)


def create_specialist_role(
    conn: sqlite3.Connection,
    *,
    actor: ActorContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Add a specialist role while strictly blocking parallel commanders or broken reporting lines."""
    require_commander_or_owner(actor, "register a new specialist role")

    role_tier = str(payload.get("role_tier", "SPECIALIST")).strip().upper()
    reports_to_slug = str(payload.get("reports_to_slug", COMMANDER_ROLE_SLUG)).strip()
    enforce_hierarchy_invariants(role_tier, reports_to_slug, is_seed=False)

    slug = str(payload.get("slug", "")).strip().lower()
    display_name = str(payload.get("display_name", "")).strip()
    marvel_identity = str(payload.get("marvel_identity", display_name)).strip()
    role_title = str(payload.get("role_title", "")).strip()
    responsibilities = str(payload.get("responsibilities", "")).strip()
    boundaries = str(payload.get("boundaries", "")).strip()
    prohibited = str(payload.get("prohibited_actions", "")).strip()
    capability = str(payload.get("execution_capability", "manual")).strip()
    department_id = payload.get("department_id")

    if not slug or not display_name or not role_title or not responsibilities:
        raise ValidationError(
            "slug, display_name, role_title, and responsibilities are required."
        )
    if capability not in {"manual", "deterministic_local", "mock_demo", "openai_compatible_disabled"}:
        raise ValidationError(f"Invalid execution_capability '{capability}'.")

    commander = get_commander_role(conn)
    now = utc_now()
    with transaction(conn):
        try:
            cur = conn.execute(
                """
                INSERT INTO roles (
                    slug, display_name, marvel_identity, role_title, department_id,
                    role_tier, reports_to_role_id, oversight_escalates_to_owner,
                    responsibilities, boundaries, prohibited_actions,
                    execution_capability, is_active, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, 1, ?)
                """,
                (
                    slug,
                    display_name,
                    marvel_identity,
                    role_title,
                    department_id,
                    role_tier,
                    commander["id"],
                    responsibilities,
                    boundaries or "Operates strictly within assigned scope and reports to Sirfaraz.",
                    prohibited or "Cannot bypass Sirfaraz, alter strategy, self-approve work, or commit external spend.",
                    capability,
                    now,
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise ValidationError(f"Cannot create role '{slug}': {exc}") from exc

        role_id = cur.lastrowid
        record_audit(
            conn,
            actor=actor,
            entity_type="role",
            entity_id=role_id,
            action="create_specialist_role",
            reason=f"Registered specialist role {display_name} reporting to Sirfaraz",
            details={"slug": slug, "role_tier": role_tier, "execution_capability": capability},
        )
    return get_role_by_id(conn, int(role_id))
