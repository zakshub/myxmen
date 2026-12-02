"""Canonical controlled vocabularies from the MYXMEN foundation documents."""

from __future__ import annotations

# Fixed Company Authority Constants (docs/03-governance-and-authority.md)
OWNER_CANONICAL_NAME = "Zak"
OWNER_MARVEL_NAME = "The One Above All"
OWNER_ROLE_SLUG = "zak-owner"

COMMANDER_CANONICAL_NAME = "Sirfaraz"
COMMANDER_MARVEL_NAME = "Nick Fury"
COMMANDER_ROLE_SLUG = "sirfaraz-commander"

OVERSIGHT_ROLE_SLUG = "living-tribunal"

ROLE_TIERS = ("OWNER", "COMMANDER", "SPECIALIST", "OVERSIGHT")

# Intake types (docs/02-operating-model.md §2)
WORK_TYPES = ("project", "feature")

# 11 Operating Stages (docs/02-operating-model.md §3)
OPERATING_STAGES = (
    "receive",
    "clarify",
    "discover",
    "define",
    "plan",
    "approve",
    "produce",
    "verify",
    "release",
    "handover",
    "learn",
)

STAGE_LABELS = {
    "receive": "1. Receive",
    "clarify": "2. Clarify",
    "discover": "3. Discover",
    "define": "4. Define",
    "plan": "5. Plan",
    "approve": "6. Approve",
    "produce": "7. Produce",
    "verify": "8. Verify",
    "release": "9. Release",
    "handover": "10. Handover",
    "learn": "11. Learn",
}

# Controlled 17-State Status Vocabulary (docs/02-operating-model.md §5)
STATUS_VOCABULARY = (
    "Proposed",
    "Needs Clarification",
    "Ready for Planning",
    "Planned",
    "Awaiting Approval",
    "Ready",
    "In Progress",
    "Blocked",
    "In Review",
    "Changes Requested",
    "Verified",
    "Ready for Release",
    "Released",
    "Delivered",
    "Accepted",
    "Rejected",
    "Cancelled",
)

# Operational Control States for human Pause/Resume/Stop (docs/07 §6)
OPERATIONAL_CONTROLS = ("active", "paused", "stopped", "closed")

# Priority levels
PRIORITIES = ("critical", "high", "medium", "low")

# Risk levels & categories (docs/08-quality-and-risk.md §4)
RISK_LEVELS = ("critical", "high", "medium", "low")
RISK_CATEGORIES = (
    "product_user_harm",
    "security_privacy",
    "legal_regulatory",
    "financial_commercial",
    "technical_operational",
    "data_quality_integrity",
    "vendor_dependency",
    "reputation_trust",
)
RISK_STATUSES = ("open", "mitigating", "accepted", "closed", "escalated")

# Epistemic Evidence Types (docs/06-end-to-end-workflow.md §3)
EVIDENCE_EPISTEMIC_TYPES = (
    "verified_fact",
    "source_backed",
    "human_supplied",
    "hypothesis",
    "assumption",
    "unknown",
)

# Requirement types
REQUIREMENT_TYPES = ("functional", "non_functional", "constraint", "exclusion")
REQUIREMENT_STATUSES = ("draft", "clarified", "approved", "implemented", "verified", "deferred")

# Assumption statuses
ASSUMPTION_STATUSES = ("open", "validated", "invalidated")

# Sensitivity levels (docs/09 §3)
SENSITIVITY_LEVELS = ("public", "internal", "confidential", "restricted")

# Decision classes and default authorities (docs/03-governance-and-authority.md §6)
DECISION_CLASSES = {
    "routine_task_sequencing": "COMMANDER",
    "specialist_method_within_scope": "SPECIALIST",
    "cross_department_coordination": "COMMANDER",
    "requirement_ambiguity_scope": "OWNER",
    "major_scope_change": "OWNER",
    "budget_external_commitment": "OWNER",
    "legal_regulatory_risk": "OWNER",
    "security_exception": "OWNER",
    "production_release": "OWNER",
    "final_delivery_acceptance": "OWNER",
}

DECISION_STATUSES = ("proposed", "approved", "rejected", "superseded", "deferred")

# Approval Queue statuses
APPROVAL_STATUSES = ("pending", "approved", "rejected", "clarification_requested")

# Specialist Execution Modes (Honest provenance labeling per Mandate §4 M3)
EXECUTION_MODES = (
    "manual",
    "deterministic_local",
    "mock_demo",
    "openai_compatible",
)

EXECUTION_MODE_LABELS = {
    "manual": "Manual (Human-Operated)",
    "deterministic_local": "Local Rule-Based Analyzer (Non-LLM)",
    "mock_demo": "Simulated Mock Drill (Demo Only)",
    "openai_compatible": "External OpenAI-Compatible Model",
}

SPECIALIST_RUN_STATUSES = (
    "packaged",
    "running",
    "submitted",
    "in_review",
    "approved",
    "changes_requested",
    "failed",
    "timed_out",
    "escalated",
    "blocked",
)

# Quality Gates A-G (docs/08-quality-and-risk.md §2)
QUALITY_GATES = (
    ("A", "Intake Quality", "Request has a clear outcome, owner, context, and known constraints."),
    ("B", "Definition Quality", "Requirements are testable, scope is explicit, assumptions visible, acceptance criteria exist."),
    ("C", "Design & Architecture Quality", "Designs and architecture address approved requirements, user needs, maintainability, and constraints."),
    ("D", "Production Quality", "Artifacts are complete enough for review, traceable to work items, with implementation notes."),
    ("E", "Verification Quality", "Independent checks performed and evidence attached. Failures are visible, not hidden."),
    ("F", "Release Quality", "Known risks, rollback approach, operational readiness, and required approvals are documented."),
    ("G", "Handover Quality", "Deliverables, limitations, support expectations, and acceptance status are clear."),
)

# Honest Verification Outcomes (docs/08-quality-and-risk.md §9)
VERIFICATION_OUTCOMES = (
    "passed",
    "failed",
    "blocked",
    "not_run",
    "not_applicable",
    "inconclusive",
)

VERIFICATION_CATEGORIES = (
    "requirement_traceability",
    "design_review",
    "functional_test",
    "integration_test",
    "accessibility_review",
    "security_review",
    "performance_review",
    "edge_case_analysis",
    "acceptance_evaluation",
)

DEFECT_SEVERITIES = ("none", "low", "medium", "high", "critical")

# Meeting justification triggers (docs/07-human-collaboration.md §2)
MEETING_JUSTIFICATIONS = (
    "ambiguous_requirements",
    "stakeholder_disagreement",
    "high_impact_decision",
    "live_design_walkthrough",
    "release_or_incident_coordination",
    "owner_requested",
)

MEETING_NOTES_PROVENANCE = (
    "human_notes",
    "structured_summary_unverified",
    "participant_confirmed_minutes",
)

# Validated work item state transition graph (explicit state machine)
ALLOWED_STATUS_TRANSITIONS: dict[str, set[str]] = {
    "Proposed": {"Needs Clarification", "Ready for Planning", "Rejected", "Cancelled"},
    "Needs Clarification": {"Ready for Planning", "Proposed", "Blocked", "Rejected", "Cancelled"},
    "Ready for Planning": {"Planned", "Needs Clarification", "Blocked", "Cancelled"},
    "Planned": {"Awaiting Approval", "Ready", "Needs Clarification", "Blocked", "Cancelled"},
    "Awaiting Approval": {"Ready", "Planned", "Changes Requested", "Rejected", "Blocked", "Cancelled"},
    "Ready": {"In Progress", "Blocked", "Awaiting Approval", "Cancelled"},
    "In Progress": {"In Review", "Blocked", "Changes Requested", "Ready", "Cancelled"},
    "Blocked": {"Ready", "In Progress", "Needs Clarification", "Planned", "Awaiting Approval", "Cancelled"},
    "In Review": {"Verified", "Changes Requested", "Blocked", "Rejected"},
    "Changes Requested": {"In Progress", "Planned", "Needs Clarification", "Blocked", "Cancelled"},
    "Verified": {"Ready for Release", "Delivered", "Changes Requested", "Blocked"},
    "Ready for Release": {"Released", "Blocked", "Changes Requested"},
    "Released": {"Delivered", "Blocked"},
    "Delivered": {"Accepted", "Changes Requested", "Rejected"},
    "Accepted": set(),
    "Rejected": {"Proposed", "Cancelled"},
    "Cancelled": {"Proposed"},
}
