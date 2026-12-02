"""Hard governance and authority enforcement rules for MYXMEN.

Implements docs/03-governance-and-authority.md, docs/02-operating-model.md,
and docs/08-quality-and-risk.md at the domain logic layer.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from myxmen.domain.constants import (
    ALLOWED_STATUS_TRANSITIONS,
    COMMANDER_CANONICAL_NAME,
    COMMANDER_ROLE_SLUG,
    DECISION_CLASSES,
    OWNER_CANONICAL_NAME,
    OWNER_ROLE_SLUG,
    STATUS_VOCABULARY,
)
from myxmen.errors import AuthorityError, GovernanceBlockedError, ValidationError


@dataclass(frozen=True)
class ActorContext:
    """Represents the authenticated local operator performing an action."""

    actor_name: str
    role_slug: str
    role_tier: str  # OWNER | COMMANDER | SPECIALIST | OVERSIGHT

    @property
    def is_owner(self) -> bool:
        return self.role_tier == "OWNER" and self.role_slug == OWNER_ROLE_SLUG

    @property
    def is_commander(self) -> bool:
        return self.role_tier == "COMMANDER" and self.role_slug == COMMANDER_ROLE_SLUG

    @property
    def is_executive(self) -> bool:
        return self.is_owner or self.is_commander


ZAK_ACTOR = ActorContext(
    actor_name=OWNER_CANONICAL_NAME,
    role_slug=OWNER_ROLE_SLUG,
    role_tier="OWNER",
)

SIRFARAZ_ACTOR = ActorContext(
    actor_name=COMMANDER_CANONICAL_NAME,
    role_slug=COMMANDER_ROLE_SLUG,
    role_tier="COMMANDER",
)


def require_owner(actor: ActorContext, action_description: str) -> None:
    """Enforce that an owner-reserved action is executed only by Zak."""
    if not actor.is_owner:
        raise AuthorityError(
            f"Authority denied: '{action_description}' is reserved exclusively for "
            f"{OWNER_CANONICAL_NAME} (Owner). Current actor '{actor.actor_name}' "
            f"({actor.role_tier}) cannot execute or override owner-reserved decisions.",
            details={
                "required_tier": "OWNER",
                "required_actor": OWNER_CANONICAL_NAME,
                "current_actor": actor.actor_name,
                "current_tier": actor.role_tier,
                "action": action_description,
            },
        )


def require_commander_or_owner(actor: ActorContext, action_description: str) -> None:
    """Enforce Sirfaraz command authority (or Zak ultimate authority)."""
    if not actor.is_executive:
        raise AuthorityError(
            f"Authority denied: '{action_description}' requires central command authority "
            f"({COMMANDER_CANONICAL_NAME}) or owner authority ({OWNER_CANONICAL_NAME}). "
            f"Specialists report through {COMMANDER_CANONICAL_NAME} and cannot bypass command.",
            details={
                "required_tiers": ["OWNER", "COMMANDER"],
                "current_actor": actor.actor_name,
                "current_tier": actor.role_tier,
                "action": action_description,
            },
        )


def enforce_decision_authority(actor: ActorContext, decision_class: str) -> None:
    """Validate actor authority against the docs/03 §6 Decision Classes table."""
    if decision_class not in DECISION_CLASSES:
        raise ValidationError(
            f"Unknown decision class '{decision_class}'.",
            details={"allowed": sorted(DECISION_CLASSES.keys())},
        )
    required_tier = DECISION_CLASSES[decision_class]
    if required_tier == "OWNER":
        require_owner(actor, f"approve decision class '{decision_class}'")
    elif required_tier == "COMMANDER":
        require_commander_or_owner(actor, f"approve decision class '{decision_class}'")


def enforce_independent_reviewer(
    owner_role_id: int | None,
    reviewer_role_id: int | None,
    context_label: str = "work item",
) -> None:
    """Enforce docs/02 §7 & docs/08 §3: a creator cannot independently approve their own work."""
    if owner_role_id is not None and reviewer_role_id is not None and owner_role_id == reviewer_role_id:
        raise AuthorityError(
            f"Independence violation on {context_label}: the assigned specialist cannot "
            "be their own independent reviewer or verifier (docs/03 §4, docs/08 §3).",
            details={
                "owner_role_id": owner_role_id,
                "reviewer_role_id": reviewer_role_id,
            },
        )


def enforce_hierarchy_invariants(
    role_tier: str,
    reports_to_slug: str | None,
    *,
    is_seed: bool = False,
) -> None:
    """Prevent creation of a second commander or parallel executive chain."""
    if not is_seed and role_tier in {"OWNER", "COMMANDER"}:
        raise AuthorityError(
            "Fixed command hierarchy cannot be altered: MYXMEN has exactly one Owner "
            f"({OWNER_CANONICAL_NAME}) and one sole Central Commander ({COMMANDER_CANONICAL_NAME}). "
            "No parallel commander or competing executive chain is permitted.",
            details={"attempted_tier": role_tier},
        )
    if role_tier in {"SPECIALIST", "OVERSIGHT"} and reports_to_slug != COMMANDER_ROLE_SLUG:
        raise AuthorityError(
            f"All specialist and oversight roles must report operationally through "
            f"{COMMANDER_CANONICAL_NAME} ({COMMANDER_ROLE_SLUG}).",
            details={"attempted_reports_to": reports_to_slug},
        )


def enforce_status_transition(
    current_status: str,
    new_status: str,
    reason: str | None,
    *,
    actor: ActorContext,
    entity_label: str = "work item",
) -> None:
    """Enforce controlled 17-state transitions and mandatory audit rationale."""
    if new_status not in STATUS_VOCABULARY:
        raise ValidationError(
            f"Invalid status '{new_status}'. Must use MYXMEN controlled status vocabulary.",
            details={"allowed_statuses": list(STATUS_VOCABULARY)},
        )
    if current_status == new_status:
        return
    allowed = ALLOWED_STATUS_TRANSITIONS.get(current_status, set())
    if new_status not in allowed:
        raise GovernanceBlockedError(
            f"Invalid {entity_label} transition from '{current_status}' to '{new_status}'.",
            details={
                "current_status": current_status,
                "attempted_status": new_status,
                "allowed_next": sorted(allowed),
            },
        )
    if not reason or not reason.strip():
        raise ValidationError(
            f"Status change on {entity_label} from '{current_status}' to '{new_status}' "
            "requires an explicit reason for the audit trail (docs/02 §5)."
        )
    if new_status in {"Accepted", "Released"} and not actor.is_owner:
        require_owner(actor, f"transition {entity_label} to '{new_status}'")


def enforce_project_not_halted(operational_control: str, action_description: str) -> None:
    """Prevent active production execution while a project is paused or stopped by Zak."""
    if operational_control == "paused":
        raise GovernanceBlockedError(
            f"Cannot '{action_description}' while the project is PAUSED by Owner control. "
            f"{OWNER_CANONICAL_NAME} must resume the project first.",
            details={"operational_control": "paused"},
        )
    if operational_control == "stopped":
        raise GovernanceBlockedError(
            f"Cannot '{action_description}' because the project has been STOPPED by Owner control. "
            f"{OWNER_CANONICAL_NAME} must explicitly resume or reopen the project.",
            details={"operational_control": "stopped"},
        )
    if operational_control == "closed":
        raise GovernanceBlockedError(
            f"Cannot '{action_description}' because the project is CLOSED.",
            details={"operational_control": "closed"},
        )


def evaluate_release_blockers(
    *,
    verifications: list[dict[str, Any]],
    risks: list[dict[str, Any]],
    approvals: list[dict[str, Any]],
    rollback_plan: str | None,
    evidence_count: int,
) -> list[dict[str, str]]:
    """Evaluate all 6 mandatory release blockers from docs/08-quality-and-risk.md §8."""
    blockers: list[dict[str, str]] = []

    # 1. Critical defect unresolved
    critical_defects = [
        v for v in verifications
        if v.get("defect_severity") == "critical" and v.get("outcome") in {"failed", "blocked"}
    ]
    if critical_defects:
        blockers.append({
            "rule": "unresolved_critical_defect",
            "message": f"{len(critical_defects)} critical defect verification(s) remain unresolved.",
        })

    # 2. Required tests not run, failed, or inconclusive (never convert missing evidence to pass)
    if not verifications:
        blockers.append({
            "rule": "no_verification_checks",
            "message": "No independent verification checks have been recorded.",
        })
    else:
        non_passing = [
            v for v in verifications
            if v.get("outcome") not in {"passed", "not_applicable"}
        ]
        if non_passing:
            blockers.append({
                "rule": "incomplete_or_failed_verification",
                "message": (
                    f"{len(non_passing)} verification check(s) are failed, blocked, not_run, "
                    "or inconclusive. Missing or inconclusive evidence cannot pass a release gate."
                ),
            })

    # 3. Material security concern unresolved
    unresolved_security = [
        r for r in risks
        if r.get("category") == "security_privacy"
        and r.get("impact") in {"high", "critical"}
        and r.get("status") not in {"closed", "accepted"}
    ]
    if unresolved_security:
        blockers.append({
            "rule": "unresolved_security_risk",
            "message": f"{len(unresolved_security)} high/critical security & privacy risk(s) remain unresolved.",
        })

    # 4. Required release approval missing
    approved_release = [
        a for a in approvals
        if a.get("approval_type") == "production_release" and a.get("status") == "approved"
    ]
    if not approved_release:
        blockers.append({
            "rule": "missing_release_approval",
            "message": f"Required production release approval from {OWNER_CANONICAL_NAME} is missing.",
        })

    # 5. Rollback plan missing
    if not rollback_plan or len(rollback_plan.strip()) < 15:
        blockers.append({
            "rule": "missing_rollback_plan",
            "message": "Documented rollback and recovery plan is missing or insufficient.",
        })

    # 6. Evidence insufficient
    if evidence_count < 1:
        blockers.append({
            "rule": "insufficient_evidence",
            "message": "At least one linked artifact or verification evidence record is required.",
        })

    return blockers
