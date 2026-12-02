"""Ordered, idempotent SQLite schema migrations for MYXMEN.

Encodes database-level governance invariants:
- Singleton Owner (Zak) and singleton Central Commander (Sirfaraz) via partial UNIQUE indexes.
- Independent review enforcement via CHECK (reviewer_role_id IS NULL OR reviewer_role_id != owner_role_id).
- Strict foreign keys and controlled enum CHECK constraints across operational tables.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

MIGRATION_001_INITIAL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    applied_at TEXT NOT NULL
);

-- 1. Organization & Departments
CREATE TABLE IF NOT EXISTS departments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL UNIQUE,
    purpose TEXT NOT NULL,
    display_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

-- 2. Roles & Agent/Human Identities (Marvel Role Mapping)
CREATE TABLE IF NOT EXISTS roles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    marvel_identity TEXT NOT NULL,
    role_title TEXT NOT NULL,
    department_id INTEGER REFERENCES departments(id) ON DELETE SET NULL,
    role_tier TEXT NOT NULL CHECK (role_tier IN ('OWNER', 'COMMANDER', 'SPECIALIST', 'OVERSIGHT')),
    reports_to_role_id INTEGER REFERENCES roles(id) ON DELETE RESTRICT,
    oversight_escalates_to_owner INTEGER NOT NULL DEFAULT 0 CHECK (oversight_escalates_to_owner IN (0, 1)),
    responsibilities TEXT NOT NULL,
    boundaries TEXT NOT NULL,
    prohibited_actions TEXT NOT NULL,
    execution_capability TEXT NOT NULL CHECK (execution_capability IN ('human_authority', 'manual', 'deterministic_local', 'mock_demo', 'openai_compatible_disabled')),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL
);

-- Hard DB-level singleton constraints: exactly ONE Owner (Zak) and ONE Central Commander (Sirfaraz)
CREATE UNIQUE INDEX IF NOT EXISTS idx_roles_singleton_owner
    ON roles(role_tier) WHERE role_tier = 'OWNER';
CREATE UNIQUE INDEX IF NOT EXISTS idx_roles_singleton_commander
    ON roles(role_tier) WHERE role_tier = 'COMMANDER';

-- 3. Projects & Feature Requests (Intake + Workspace)
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    work_type TEXT NOT NULL CHECK (work_type IN ('project', 'feature')),
    parent_project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    requestor TEXT NOT NULL,
    stakeholders_summary TEXT NOT NULL DEFAULT '',
    problem_statement TEXT NOT NULL,
    desired_outcome TEXT NOT NULL,
    context_notes TEXT NOT NULL DEFAULT '',
    scope_summary TEXT NOT NULL DEFAULT '',
    constraints TEXT NOT NULL DEFAULT '',
    exclusions TEXT NOT NULL DEFAULT '',
    target_users TEXT NOT NULL DEFAULT '',
    target_timing TEXT NOT NULL DEFAULT '',
    known_dependencies TEXT NOT NULL DEFAULT '',
    data_sensitivity TEXT NOT NULL DEFAULT 'internal' CHECK (data_sensitivity IN ('public', 'internal', 'confidential', 'restricted')),
    risk_indicators TEXT NOT NULL DEFAULT '',
    operating_stage TEXT NOT NULL DEFAULT 'receive' CHECK (operating_stage IN (
        'receive', 'clarify', 'discover', 'define', 'plan',
        'approve', 'produce', 'verify', 'release', 'handover', 'learn'
    )),
    status TEXT NOT NULL DEFAULT 'Proposed',
    operational_control TEXT NOT NULL DEFAULT 'active' CHECK (operational_control IN ('active', 'paused', 'stopped', 'closed')),
    control_reason TEXT NOT NULL DEFAULT '',
    control_actor TEXT NOT NULL DEFAULT '',
    control_updated_at TEXT,
    priority TEXT NOT NULL DEFAULT 'medium' CHECK (priority IN ('critical', 'high', 'medium', 'low')),
    commander_role_id INTEGER NOT NULL REFERENCES roles(id),
    is_demo INTEGER NOT NULL DEFAULT 0 CHECK (is_demo IN (0, 1)),
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- 4. Stakeholders
CREATE TABLE IF NOT EXISTS stakeholders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    role_title TEXT NOT NULL,
    decision_authority TEXT NOT NULL DEFAULT 'consulted',
    contact_notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

-- 5. Requirements & Acceptance Criteria
CREATE TABLE IF NOT EXISTS requirements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    req_type TEXT NOT NULL DEFAULT 'functional' CHECK (req_type IN ('functional', 'non_functional', 'constraint', 'exclusion')),
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    acceptance_criteria TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'medium' CHECK (priority IN ('critical', 'high', 'medium', 'low')),
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'clarified', 'approved', 'implemented', 'verified', 'deferred')),
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(project_id, code)
);

-- 6. Assumptions & Clarifications Register
CREATE TABLE IF NOT EXISTS assumptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    statement TEXT NOT NULL,
    clarification_question TEXT NOT NULL DEFAULT '',
    confidence TEXT NOT NULL DEFAULT 'medium' CHECK (confidence IN ('high', 'medium', 'low')),
    validation_plan TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'validated', 'invalidated')),
    owner_role_id INTEGER REFERENCES roles(id),
    resolution_notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- 7. Discovery Evidence Register (6 epistemic classes per docs/06 §3)
CREATE TABLE IF NOT EXISTS discovery_evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    epistemic_type TEXT NOT NULL CHECK (epistemic_type IN (
        'verified_fact', 'source_backed', 'human_supplied', 'hypothesis', 'assumption', 'unknown'
    )),
    summary TEXT NOT NULL,
    source_reference TEXT NOT NULL DEFAULT '',
    author_role_id INTEGER REFERENCES roles(id),
    sensitivity TEXT NOT NULL DEFAULT 'internal' CHECK (sensitivity IN ('public', 'internal', 'confidential', 'restricted')),
    created_at TEXT NOT NULL
);

-- 8. Milestones
CREATE TABLE IF NOT EXISTS milestones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    exit_criteria TEXT NOT NULL,
    sequence_order INTEGER NOT NULL DEFAULT 1,
    target_date TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Planned',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(project_id, code)
);

-- 9. Work Items (Full Work Item Contract per docs/02 §4 & §6)
CREATE TABLE IF NOT EXISTS work_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    milestone_id INTEGER REFERENCES milestones(id) ON DELETE SET NULL,
    code TEXT NOT NULL,
    title TEXT NOT NULL,
    objective TEXT NOT NULL,
    rationale TEXT NOT NULL DEFAULT '',
    scope TEXT NOT NULL DEFAULT '',
    exclusions TEXT NOT NULL DEFAULT '',
    required_inputs TEXT NOT NULL DEFAULT '',
    owner_role_id INTEGER NOT NULL REFERENCES roles(id),
    reviewer_role_id INTEGER REFERENCES roles(id),
    priority TEXT NOT NULL DEFAULT 'medium' CHECK (priority IN ('critical', 'high', 'medium', 'low')),
    status TEXT NOT NULL DEFAULT 'Planned',
    acceptance_criteria TEXT NOT NULL,
    risk_level TEXT NOT NULL DEFAULT 'medium' CHECK (risk_level IN ('critical', 'high', 'medium', 'low')),
    expected_artifacts TEXT NOT NULL DEFAULT '',
    evidence_summary TEXT NOT NULL DEFAULT '',
    estimate_hours REAL NOT NULL DEFAULT 0,
    assignment_rationale TEXT NOT NULL DEFAULT '',
    allowed_context TEXT NOT NULL DEFAULT '',
    prohibited_decisions TEXT NOT NULL DEFAULT 'Do not change approved scope, bypass Sirfaraz, commit external spend, or self-approve work.',
    escalation_trigger TEXT NOT NULL DEFAULT 'Escalate to Sirfaraz on ambiguity, dependency blocker, safety violation, or timeout.',
    assigned_by TEXT NOT NULL DEFAULT 'Sirfaraz',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(project_id, code),
    CHECK (reviewer_role_id IS NULL OR reviewer_role_id != owner_role_id)
);

-- 10. Work Item Dependencies
CREATE TABLE IF NOT EXISTS work_item_dependencies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    work_item_id INTEGER NOT NULL REFERENCES work_items(id) ON DELETE CASCADE,
    depends_on_item_id INTEGER NOT NULL REFERENCES work_items(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    UNIQUE(work_item_id, depends_on_item_id),
    CHECK (work_item_id != depends_on_item_id)
);

-- 11. Specialist Execution Runs (Honest Execution Mode Tracking)
CREATE TABLE IF NOT EXISTS specialist_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    work_item_id INTEGER NOT NULL REFERENCES work_items(id) ON DELETE CASCADE,
    role_id INTEGER NOT NULL REFERENCES roles(id),
    reviewer_role_id INTEGER REFERENCES roles(id),
    execution_mode TEXT NOT NULL CHECK (execution_mode IN ('manual', 'deterministic_local', 'mock_demo', 'openai_compatible')),
    attempt_number INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL CHECK (status IN (
        'packaged', 'running', 'submitted', 'in_review', 'approved',
        'changes_requested', 'failed', 'timed_out', 'escalated', 'blocked'
    )),
    context_package_json TEXT NOT NULL,
    output_json TEXT NOT NULL DEFAULT '{}',
    failure_reason TEXT NOT NULL DEFAULT '',
    escalation_notes TEXT NOT NULL DEFAULT '',
    review_notes TEXT NOT NULL DEFAULT '',
    reviewed_by TEXT NOT NULL DEFAULT '',
    started_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    CHECK (reviewer_role_id IS NULL OR reviewer_role_id != role_id)
);

-- 12. Artifacts & Evidence Records
CREATE TABLE IF NOT EXISTS artifacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    work_item_id INTEGER REFERENCES work_items(id) ON DELETE SET NULL,
    specialist_run_id INTEGER REFERENCES specialist_runs(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    artifact_type TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    location_or_uri TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL DEFAULT '',
    content_sha256 TEXT NOT NULL,
    author_role_id INTEGER REFERENCES roles(id),
    author_name TEXT NOT NULL,
    verification_status TEXT NOT NULL DEFAULT 'unverified' CHECK (verification_status IN ('unverified', 'verified', 'rejected', 'superseded')),
    sensitivity TEXT NOT NULL DEFAULT 'internal' CHECK (sensitivity IN ('public', 'internal', 'confidential', 'restricted')),
    created_at TEXT NOT NULL
);

-- 13. Decision Register (Append-Oriented with Supersede Chain)
CREATE TABLE IF NOT EXISTS decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    decision_class TEXT NOT NULL,
    statement TEXT NOT NULL,
    context TEXT NOT NULL,
    options_json TEXT NOT NULL DEFAULT '[]',
    recommendation TEXT NOT NULL DEFAULT '',
    decision_owner TEXT NOT NULL,
    required_tier TEXT NOT NULL CHECK (required_tier IN ('OWNER', 'COMMANDER', 'SPECIALIST')),
    status TEXT NOT NULL DEFAULT 'proposed' CHECK (status IN ('proposed', 'approved', 'rejected', 'superseded', 'deferred')),
    rationale TEXT NOT NULL DEFAULT '',
    affected_items TEXT NOT NULL DEFAULT '',
    revisit_trigger TEXT NOT NULL DEFAULT '',
    supersedes_decision_id INTEGER REFERENCES decisions(id) ON DELETE SET NULL,
    decided_by TEXT NOT NULL DEFAULT '',
    decided_at TEXT,
    created_at TEXT NOT NULL,
    UNIQUE(project_id, code)
);

-- 14. Human Approval Queue (8-Point Decision-Ready Brief per docs/07 §5)
CREATE TABLE IF NOT EXISTS approvals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    decision_id INTEGER REFERENCES decisions(id) ON DELETE SET NULL,
    work_item_id INTEGER REFERENCES work_items(id) ON DELETE SET NULL,
    approval_type TEXT NOT NULL,
    title TEXT NOT NULL,
    what_is_needed TEXT NOT NULL,
    why_now TEXT NOT NULL,
    options_summary TEXT NOT NULL,
    tradeoffs TEXT NOT NULL,
    supporting_evidence TEXT NOT NULL,
    delay_impact TEXT NOT NULL,
    option_risks TEXT NOT NULL,
    exact_authorization TEXT NOT NULL,
    required_tier TEXT NOT NULL DEFAULT 'OWNER' CHECK (required_tier IN ('OWNER', 'COMMANDER')),
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected', 'clarification_requested')),
    requested_by TEXT NOT NULL,
    resolved_by TEXT NOT NULL DEFAULT '',
    resolution_notes TEXT NOT NULL DEFAULT '',
    resolved_at TEXT,
    created_at TEXT NOT NULL
);

-- 15. Risk Register (All 11 Fields per docs/08 §5)
CREATE TABLE IF NOT EXISTS risks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    description TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN (
        'product_user_harm', 'security_privacy', 'legal_regulatory', 'financial_commercial',
        'technical_operational', 'data_quality_integrity', 'vendor_dependency', 'reputation_trust'
    )),
    likelihood TEXT NOT NULL CHECK (likelihood IN ('critical', 'high', 'medium', 'low')),
    impact TEXT NOT NULL CHECK (impact IN ('critical', 'high', 'medium', 'low')),
    evidence_uncertainty TEXT NOT NULL DEFAULT '',
    mitigation TEXT NOT NULL,
    contingency TEXT NOT NULL DEFAULT '',
    owner_role_id INTEGER NOT NULL REFERENCES roles(id),
    escalation_requirement TEXT NOT NULL DEFAULT 'Escalate to Sirfaraz; escalate to Zak if high/critical.',
    acceptance_authority TEXT NOT NULL DEFAULT 'Zak',
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'mitigating', 'accepted', 'closed', 'escalated')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(project_id, code)
);

-- 16. Meetings & Action Items (docs/07 §3-4)
CREATE TABLE IF NOT EXISTS meetings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    title TEXT NOT NULL,
    justification_type TEXT NOT NULL CHECK (justification_type IN (
        'ambiguous_requirements', 'stakeholder_disagreement', 'high_impact_decision',
        'live_design_walkthrough', 'release_or_incident_coordination', 'owner_requested'
    )),
    purpose TEXT NOT NULL,
    scheduled_at TEXT NOT NULL,
    timezone TEXT NOT NULL DEFAULT 'UTC',
    channel_adapter TEXT NOT NULL DEFAULT 'local_inbox',
    participants_json TEXT NOT NULL DEFAULT '[]',
    agenda TEXT NOT NULL,
    relevant_docs TEXT NOT NULL DEFAULT '',
    discussion_summary TEXT NOT NULL DEFAULT '',
    notes_provenance TEXT NOT NULL DEFAULT 'human_notes' CHECK (notes_provenance IN (
        'human_notes', 'structured_summary_unverified', 'participant_confirmed_minutes'
    )),
    decisions_summary TEXT NOT NULL DEFAULT '',
    unresolved_questions TEXT NOT NULL DEFAULT '',
    risks_objections TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'scheduled' CHECK (status IN ('scheduled', 'held', 'confirmed', 'cancelled')),
    confirmed_by TEXT NOT NULL DEFAULT '',
    confirmed_at TEXT,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(project_id, code)
);

CREATE TABLE IF NOT EXISTS meeting_actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    meeting_id INTEGER NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    owner_role_id INTEGER NOT NULL REFERENCES roles(id),
    due_date TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'converted', 'completed')),
    converted_work_item_id INTEGER REFERENCES work_items(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
);

-- 17. Quality Gates A-G
CREATE TABLE IF NOT EXISTS quality_gates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    gate_code TEXT NOT NULL CHECK (gate_code IN ('A', 'B', 'C', 'D', 'E', 'F', 'G')),
    gate_name TEXT NOT NULL,
    criteria TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'not_started' CHECK (status IN ('not_started', 'in_review', 'passed', 'blocked', 'failed')),
    reviewer_role_id INTEGER REFERENCES roles(id),
    evidence_notes TEXT NOT NULL DEFAULT '',
    evaluated_by TEXT NOT NULL DEFAULT '',
    evaluated_at TEXT,
    UNIQUE(project_id, gate_code)
);

-- 18. Independent Verification & Test Records (Honest 6-State Outcomes per docs/08 §9)
CREATE TABLE IF NOT EXISTS verifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    work_item_id INTEGER REFERENCES work_items(id) ON DELETE SET NULL,
    category TEXT NOT NULL CHECK (category IN (
        'requirement_traceability', 'design_review', 'functional_test', 'integration_test',
        'accessibility_review', 'security_review', 'performance_review',
        'edge_case_analysis', 'acceptance_evaluation'
    )),
    title TEXT NOT NULL,
    verifier_role_id INTEGER NOT NULL REFERENCES roles(id),
    outcome TEXT NOT NULL CHECK (outcome IN (
        'passed', 'failed', 'blocked', 'not_run', 'not_applicable', 'inconclusive'
    )),
    defect_severity TEXT NOT NULL DEFAULT 'none' CHECK (defect_severity IN ('none', 'low', 'medium', 'high', 'critical')),
    command_or_method TEXT NOT NULL DEFAULT '',
    evidence_summary TEXT NOT NULL,
    verified_by TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- 19. Release & Handover Records
CREATE TABLE IF NOT EXISTS releases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    version TEXT NOT NULL,
    title TEXT NOT NULL,
    package_inventory TEXT NOT NULL,
    rollback_plan TEXT NOT NULL,
    operational_readiness TEXT NOT NULL DEFAULT '',
    known_risks TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'blocked', 'ready', 'released', 'rolled_back')),
    blockers_json TEXT NOT NULL DEFAULT '[]',
    approval_id INTEGER REFERENCES approvals(id) ON DELETE SET NULL,
    prepared_by TEXT NOT NULL,
    released_by TEXT NOT NULL DEFAULT '',
    released_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(project_id, version)
);

CREATE TABLE IF NOT EXISTS handovers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL UNIQUE REFERENCES projects(id) ON DELETE CASCADE,
    release_id INTEGER REFERENCES releases(id) ON DELETE SET NULL,
    deliverable_inventory TEXT NOT NULL,
    operator_instructions TEXT NOT NULL,
    deployment_notes TEXT NOT NULL DEFAULT '',
    verification_summary TEXT NOT NULL,
    known_limitations TEXT NOT NULL,
    open_issues_risks TEXT NOT NULL DEFAULT '',
    maintenance_recommendations TEXT NOT NULL DEFAULT '',
    lessons_learned TEXT NOT NULL DEFAULT '',
    acceptance_status TEXT NOT NULL DEFAULT 'pending' CHECK (acceptance_status IN ('pending', 'accepted', 'rejected', 'closed_with_exceptions')),
    accepted_by TEXT NOT NULL DEFAULT '',
    acceptance_notes TEXT NOT NULL DEFAULT '',
    accepted_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- 20. Local Operational Inbox (Active Local Comms Adapter)
CREATE TABLE IF NOT EXISTS inbox_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
    adapter_name TEXT NOT NULL DEFAULT 'local_inbox',
    direction TEXT NOT NULL DEFAULT 'outbound_briefing' CHECK (direction IN ('outbound_briefing', 'inbound_note', 'escalation_alert')),
    sender TEXT NOT NULL,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    is_read INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0, 1)),
    created_at TEXT NOT NULL
);

-- 21. Immutable Append-Only Audit Trail
CREATE TABLE IF NOT EXISTS audit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp_utc TEXT NOT NULL,
    actor_name TEXT NOT NULL,
    actor_tier TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    project_id INTEGER,
    action TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    details_json TEXT NOT NULL DEFAULT '{}',
    prev_hash TEXT NOT NULL DEFAULT '',
    event_hash TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_work_items_project ON work_items(project_id);
CREATE INDEX IF NOT EXISTS idx_specialist_runs_item ON specialist_runs(work_item_id);
CREATE INDEX IF NOT EXISTS idx_approvals_status ON approvals(status);
CREATE INDEX IF NOT EXISTS idx_audit_events_project ON audit_events(project_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_audit_events_entity ON audit_events(entity_type, entity_id);
"""

MIGRATIONS: list[tuple[int, str, str]] = [
    (1, "001_initial_myxmen_schema", MIGRATION_001_INITIAL),
]


def run_migrations(conn: sqlite3.Connection) -> list[str]:
    """Apply all pending numbered SQLite migrations idempotently."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            applied_at TEXT NOT NULL
        );
        """
    )
    applied_rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
    applied = {int(r["version"]) for r in applied_rows}
    newly_applied: list[str] = []

    for version, name, sql in MIGRATIONS:
        if version in applied:
            continue
        now = datetime.now(timezone.utc).isoformat()
        conn.executescript(sql)
        conn.execute(
            "INSERT OR IGNORE INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
            (version, name, now),
        )
        newly_applied.append(name)

    # Ensure WAL and foreign keys remain active after executescript
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return newly_applied


def get_applied_migrations(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        "SELECT version, name, applied_at FROM schema_migrations ORDER BY version ASC"
    ).fetchall()
    return [dict(r) for r in rows]
