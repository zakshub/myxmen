"""Canonical MYXMEN Organization Roster seed and clearly marked [DEMO DATA] seed."""

from __future__ import annotations

import sqlite3
from typing import Any

from myxmen.config import Settings
from myxmen.db.connection import transaction
from myxmen.domain.constants import (
    COMMANDER_CANONICAL_NAME,
    COMMANDER_MARVEL_NAME,
    COMMANDER_ROLE_SLUG,
    OWNER_CANONICAL_NAME,
    OWNER_MARVEL_NAME,
    OWNER_ROLE_SLUG,
)
from myxmen.domain.governance import SIRFARAZ_ACTOR, ZAK_ACTOR
from myxmen.services.audit_service import record_audit, utc_now
from myxmen.services.collaboration_service import (
    add_meeting_action,
    confirm_meeting_decisions,
    create_meeting,
    record_meeting_notes,
)
from myxmen.services.governance_service import (
    create_approval_request,
    create_artifact,
    create_decision,
    create_risk,
    evaluate_quality_gate,
    record_verification,
)
from myxmen.services.org_service import get_role_by_slug
from myxmen.services.project_service import (
    create_assumption,
    create_discovery_evidence,
    create_project_intake,
    create_requirement,
    create_stakeholder,
    update_project_definition,
)
from myxmen.services.specialist_service import review_specialist_run, start_specialist_run
from myxmen.services.work_service import create_milestone, create_work_item

DEPARTMENTS: list[tuple[str, str, str, int]] = [
    ("executive-operations", "Executive Operations", "Maintain organizational direction, coordination, client communication, and meeting discipline.", 1),
    ("research-product-discovery", "Research and Product Discovery", "Establish evidence, understand the problem, and define what should be built.", 2),
    ("architecture-engineering", "Architecture and Engineering", "Translate approved requirements into a coherent, maintainable implementation.", 3),
    ("experience-creative-production", "Experience and Creative Production", "Create usable, coherent, and effective user experiences and media deliverables.", 4),
    ("quality-security-assurance", "Quality, Security, and Assurance", "Independently evaluate correctness, resilience, security, and release readiness.", 5),
    ("release-resilience", "Release and Resilience", "Manage approved deployment, operational readiness, and incident response.", 6),
    ("governance-legal-knowledge", "Governance, Legal, and Knowledge", "Preserve organizational integrity, legal awareness, records, and learning.", 7),
    ("customer-experience", "Customer Experience", "Understand feedback after delivery and feed it into continuous improvement.", 8),
]

# Tuple format: (slug, display_name, marvel_identity, role_title, dept_slug, role_tier, oversight_escalates, responsibilities, boundaries, prohibited, capability)
SPECIALIST_ROLES: list[tuple[str, str, str, str, str, str, int, str, str, str, str]] = [
    # Executive Operations (5 specialists beneath Sirfaraz)
    ("black-panther", "Black Panther", "Black Panther", "Business Strategist", "executive-operations", "SPECIALIST", 0,
     "Business models, strategic options, value proposition, commercial analysis.",
     "Advises through Sirfaraz; strategic direction remains Zak's authority.",
     "Cannot commit financial spend or change company strategy without Zak.", "manual"),
    ("pepper-potts", "Pepper Potts", "Pepper Potts", "Client and Stakeholder Lead", "executive-operations", "SPECIALIST", 0,
     "Client communication, proposals, expectations, relationship management.",
     "Single role (Rescue is not a separate agent); external commitments require Zak.",
     "Cannot send external commitments or promises without owner authorization.", "manual"),
    ("black-widow", "Black Widow", "Black Widow", "Stakeholder Intelligence", "executive-operations", "SPECIALIST", 0,
     "Meeting preparation, stakeholder concerns, negotiation context, decision readiness.",
     "Prepares briefs and intelligence for Sirfaraz and human meetings.",
     "Cannot access private external accounts or misrepresent verified facts.", "manual"),
    ("phil-coulson", "Phil Coulson", "Phil Coulson", "Meeting Coordinator", "executive-operations", "SPECIALIST", 0,
     "Scheduling, agendas, attendance, minutes, action owners, follow-ups.",
     "Schedules meetings only when justified; never claims unverified summary as transcript.",
     "Cannot invite external people without authorization or fabricate confirmations.", "manual"),
    ("captain-america", "Captain America", "Captain America", "Project Coordinator", "executive-operations", "SPECIALIST", 0,
     "Delivery coordination, priorities, accountability, cross-team dependencies.",
     "Coordinates project delivery beneath Sirfaraz; does not command the company.",
     "Cannot create a parallel command line or override Sirfaraz.", "manual"),

    # Research and Product Discovery (5)
    ("the-watcher", "The Watcher", "The Watcher", "Research Lead", "research-product-discovery", "SPECIALIST", 0,
     "Market, competitor, domain, source, and evidence research.",
     "Clearly distinguishes verified facts, source-backed findings, hypotheses, and unknowns.",
     "Cannot fabricate citations or present assumptions as verified facts.", "manual"),
    ("beast", "Beast", "Beast", "Business and Requirements Analyst", "research-product-discovery", "SPECIALIST", 0,
     "Problem analysis, business rules, requirements, metrics, process models.",
     "Flags requirement gaps, missing acceptance criteria, and implicit assumptions.",
     "Cannot silently expand approved scope.", "deterministic_local"),
    ("shuri", "Shuri", "Shuri", "Product Manager", "research-product-discovery", "SPECIALIST", 0,
     "Product vision translation, feature prioritization, product requirements, roadmap.",
     "Owns product direction; coordinates with Wasp (UX) and Miles Morales (Visual).",
     "Cannot approve major scope changes without Zak.", "manual"),
    ("professor-x", "Professor X", "Professor X", "User Research Lead", "research-product-discovery", "SPECIALIST", 0,
     "User interviews, behavior, needs, accessibility, research synthesis.",
     "Synthesizes user needs and accessibility requirements honestly.",
     "Cannot claim physical user research occurred when it did not.", "manual"),
    ("reed-richards", "Reed Richards", "Reed Richards", "Technical Research Specialist", "research-product-discovery", "SPECIALIST", 0,
     "Feasibility studies, technical experiments, emerging approaches.",
     "Evaluates tradeoffs with evidence before architecture lock-in.",
     "Cannot deploy experimental code to production without approval.", "manual"),

    # Architecture and Engineering (5)
    ("doctor-strange", "Doctor Strange", "Doctor Strange", "Chief Architect", "architecture-engineering", "SPECIALIST", 0,
     "System boundaries, architecture, integration patterns, technical decisions.",
     "Owns architecture decisions; coordinates standards with Iron Man.",
     "Cannot bypass tool-selection ADRs or vendor lock-in review.", "manual"),
    ("iron-man", "Iron Man", "Iron Man", "Engineering Lead", "architecture-engineering", "SPECIALIST", 0,
     "Engineering standards, implementation oversight, code quality, technical execution.",
     "Leads engineering execution within Doctor Strange's approved architecture.",
     "Cannot self-approve engineering output as independently verified.", "manual"),
    ("spider-man", "Spider-Man", "Spider-Man", "Frontend Engineer", "architecture-engineering", "SPECIALIST", 0,
     "Web interfaces, frontend behavior, responsive client-side implementation.",
     "Builds accessible, mobile-first and desktop-capable UIs.",
     "Cannot leave decorative mock screens claiming backend completion.", "manual"),
    ("vision", "Vision", "Vision", "Backend and Intelligent Systems Engineer", "architecture-engineering", "SPECIALIST", 0,
     "APIs, business logic, data services, AI system integration.",
     "Implements durable data models, governance enforcement, and replaceable adapters.",
     "Cannot expose secrets or enable paid LLM APIs without authorization.", "manual"),
    ("rocket-raccoon", "Rocket Raccoon", "Rocket Raccoon", "Infrastructure and Automation Engineer", "architecture-engineering", "SPECIALIST", 0,
     "Environments, deployment automation, CI/CD, reliability, operational tooling.",
     "Ensures reproducible setup across Linux Mint and Android Termux/Debian PRoot.",
     "Cannot assume Docker on Termux or run destructive ops without approval.", "manual"),

    # Experience and Creative Production (4)
    ("wasp", "Wasp", "Wasp", "UX and Interaction Designer", "experience-creative-production", "SPECIALIST", 0,
     "User journeys, information architecture, interaction patterns, usability.",
     "Owns interaction design; coordinates with Shuri and Miles Morales.",
     "Cannot duplicate product scope decisions owned by Shuri.", "manual"),
    ("miles-morales", "Miles Morales", "Miles Morales", "Visual and Creative Designer", "experience-creative-production", "SPECIALIST", 0,
     "Visual direction, typography, color, graphics, prototypes, visual assets.",
     "Owns visual craft without overriding usability or accessibility.",
     "Cannot sacrifice legibility or WCAG contrast for decoration.", "manual"),
    ("shuri-design-systems", "Shuri Design Systems Unit", "Shuri Design Systems Unit", "Design System Stewardship", "experience-creative-production", "SPECIALIST", 0,
     "Tokens, components, patterns, documentation, consistency under Shuri's product authority.",
     "Maintains cohesive design tokens and reusable patterns.",
     "Cannot introduce conflicting parallel token systems.", "manual"),
    ("star-lord", "Star-Lord", "Star-Lord", "Content and Media Producer", "experience-creative-production", "SPECIALIST", 0,
     "Writing, video, campaigns, social content, creative media.",
     "Produces clear, accurate communications aligned with verified deliverables.",
     "Cannot publish externally or exaggerate unverified capabilities.", "manual"),

    # Quality, Security, and Assurance (5)
    ("daredevil", "Daredevil", "Daredevil", "Independent QA Lead", "quality-security-assurance", "SPECIALIST", 0,
     "Acceptance verification, defect discovery, release quality assessment.",
     "Independently verifies work; never approves own artifacts.",
     "Cannot convert missing or inconclusive checks into a pass.", "deterministic_local"),
    ("hulk", "Hulk", "Hulk", "Performance Test Specialist", "quality-security-assurance", "SPECIALIST", 0,
     "Load, stress, scalability, performance bottlenecks.",
     "Measures real latency, memory boundaries (including mobile LMK limits), and stress behavior.",
     "Cannot claim load verification without measured evidence.", "manual"),
    ("winter-soldier", "Winter Soldier", "Winter Soldier", "Security Specialist", "quality-security-assurance", "SPECIALIST", 0,
     "Threat analysis, vulnerability assessment, access control, security testing.",
     "Audits secrets hygiene, LAN auth posture, and security risks.",
     "Cannot waive high/critical security exceptions (Zak-reserved).", "deterministic_local"),
    ("ant-man", "Ant-Man", "Ant-Man", "Test Automation Engineer", "quality-security-assurance", "SPECIALIST", 0,
     "Unit, integration, end-to-end, and regression automation.",
     "Maintains repeatable automated test suites across core workflows.",
     "Cannot suppress failing tests to force green builds.", "manual"),
    ("moon-knight", "Moon Knight", "Moon Knight", "Edge Case and Failure Analyst", "quality-security-assurance", "SPECIALIST", 0,
     "Boundary conditions, misuse scenarios, contradictory states, failure mode analysis.",
     "Identifies cycle bugs, authority bypasses, timeout/retry failures, and partial states.",
     "Cannot overlook contradictory state transitions.", "manual"),

    # Release and Resilience (2)
    ("war-machine", "War Machine", "War Machine", "Release and Deployment Lead", "release-resilience", "SPECIALIST", 0,
     "Release planning, deployment execution, rollback readiness, post-release checks.",
     "Evaluates all 6 release blockers and prepares rollback plans.",
     "Cannot release without verification evidence, rollback plan, and Zak authorization.", "deterministic_local"),
    ("captain-marvel", "Captain Marvel", "Captain Marvel", "Incident Response Lead", "release-resilience", "SPECIALIST", 0,
     "Incident coordination, recovery, continuity, post-incident review.",
     "Leads backup/restore recovery drills and operational continuity.",
     "Cannot hide incidents or skip post-incident learning records.", "manual"),

    # Governance, Legal, and Knowledge (4)
    ("living-tribunal", "Living Tribunal", "Living Tribunal", "Independent Governance Reviewer", "governance-legal-knowledge", "OVERSIGHT", 1,
     "Authority boundaries, decision integrity, disputes, governance exceptions.",
     "Independent oversight function; reports through Sirfaraz and may escalate commander/policy breaches directly to Zak.",
     "Not a second commander; cannot command departments or override Zak.", "deterministic_local"),
    ("she-hulk", "She-Hulk", "She-Hulk", "Legal and Compliance Coordinator", "governance-legal-knowledge", "SPECIALIST", 0,
     "Contract review coordination, privacy, intellectual property, regulatory issue spotting.",
     "Spots issues and prepares reviews; refers legal conclusions to qualified human counsel.",
     "Cannot provide binding legal advice or accept legal risk on behalf of Zak.", "manual"),
    ("jarvis", "JARVIS", "JARVIS", "Documentation and Knowledge Operations", "governance-legal-knowledge", "SPECIALIST", 0,
     "Project records, meeting notes, technical documentation, decision logs.",
     "Keeps documentation synchronized with actual implemented behavior.",
     "Cannot represent unverified summaries as official transcripts.", "manual"),
    ("wong", "Wong", "Wong", "Knowledge Steward", "governance-legal-knowledge", "SPECIALIST", 0,
     "Knowledge organization, approved references, lessons learned, reuse standards.",
     "Governs reusable organizational playbooks and record taxonomy.",
     "Cannot silently overwrite historical decisions.", "manual"),

    # Customer Experience (1)
    ("mantis", "Mantis", "Mantis", "Customer Feedback Specialist", "customer-experience", "SPECIALIST", 0,
     "Feedback collection, satisfaction signals, complaint themes, improvement insights.",
     "Feeds post-delivery observations into MYXMEN Stage 11 (Learn).",
     "Cannot fabricate customer feedback or bypass privacy rules.", "manual"),
]


def ensure_canonical_organization(conn: sqlite3.Connection) -> dict[str, int]:
    """Idempotently seed MYXMEN's fixed authority chain, 8 departments, and 33 canonical roles."""
    now = utc_now()
    dept_ids: dict[str, int] = {}

    with transaction(conn):
        for slug, name, purpose, order in DEPARTMENTS:
            conn.execute(
                """
                INSERT OR IGNORE INTO departments (slug, name, purpose, display_order, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (slug, name, purpose, order, now),
            )
            row = conn.execute("SELECT id FROM departments WHERE slug = ?", (slug,)).fetchone()
            dept_ids[slug] = int(row["id"])

        # 1. Singleton Owner: Zak (The One Above All)
        conn.execute(
            """
            INSERT OR IGNORE INTO roles (
                slug, display_name, marvel_identity, role_title, department_id,
                role_tier, reports_to_role_id, oversight_escalates_to_owner,
                responsibilities, boundaries, prohibited_actions,
                execution_capability, is_active, created_at
            ) VALUES (?, ?, ?, ?, NULL, 'OWNER', NULL, 0, ?, ?, ?, 'human_authority', 1, ?)
            """,
            (
                OWNER_ROLE_SLUG,
                OWNER_CANONICAL_NAME,
                OWNER_MARVEL_NAME,
                "Owner and Ultimate Authority",
                "Company vision, strategic direction, major scope/budget/risk approvals, pause/stop control, and final delivery acceptance.",
                "Ultimate human governance authority; delegates routine operational execution to Sirfaraz.",
                "None (ultimate authority within legal/ethical boundaries).",
                now,
            ),
        )
        owner_id = int(conn.execute("SELECT id FROM roles WHERE slug = ?", (OWNER_ROLE_SLUG,)).fetchone()["id"])

        # 2. Singleton Central Commander: Sirfaraz (Nick Fury)
        conn.execute(
            """
            INSERT OR IGNORE INTO roles (
                slug, display_name, marvel_identity, role_title, department_id,
                role_tier, reports_to_role_id, oversight_escalates_to_owner,
                responsibilities, boundaries, prohibited_actions,
                execution_capability, is_active, created_at
            ) VALUES (?, ?, ?, ?, ?, 'COMMANDER', ?, 0, ?, ?, ?, 'human_authority', 1, ?)
            """,
            (
                COMMANDER_ROLE_SLUG,
                COMMANDER_CANONICAL_NAME,
                COMMANDER_MARVEL_NAME,
                "Chief Operating Commander",
                dept_ids["executive-operations"],
                owner_id,
                "Sole central operating commander beneath Zak. Translates owner direction into objectives, coordinates all departments, assigns work, resolves routine conflicts, surfaces risks, and escalates reserved decisions to Zak.",
                "Sole operational commander; reports directly to Zak.",
                "Cannot override Zak on owner-reserved decisions, hide risks, or create a competing commander.",
                now,
            ),
        )
        commander_id = int(
            conn.execute("SELECT id FROM roles WHERE slug = ?", (COMMANDER_ROLE_SLUG,)).fetchone()["id"]
        )

        # 3. All 31 Specialists & Living Tribunal Oversight reporting to Sirfaraz
        for (
            slug,
            display_name,
            marvel_id,
            role_title,
            dept_slug,
            role_tier,
            escalates,
            resp,
            bounds,
            prohib,
            cap,
        ) in SPECIALIST_ROLES:
            conn.execute(
                """
                INSERT OR IGNORE INTO roles (
                    slug, display_name, marvel_identity, role_title, department_id,
                    role_tier, reports_to_role_id, oversight_escalates_to_owner,
                    responsibilities, boundaries, prohibited_actions,
                    execution_capability, is_active, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    slug,
                    display_name,
                    marvel_id,
                    role_title,
                    dept_ids[dept_slug],
                    role_tier,
                    commander_id,
                    escalates,
                    resp,
                    bounds,
                    prohib,
                    cap,
                    now,
                ),
            )

    role_count = conn.execute("SELECT COUNT(*) AS c FROM roles").fetchone()["c"]
    dept_count = conn.execute("SELECT COUNT(*) AS c FROM departments").fetchone()["c"]
    return {"departments": int(dept_count), "roles": int(role_count)}


def seed_demo_data(conn: sqlite3.Connection, settings: Settings) -> dict[str, Any]:
    """Seed clearly labeled [DEMO DATA] projects so the owner can inspect MYXMEN immediately."""
    ensure_canonical_organization(conn)

    existing = conn.execute("SELECT id FROM projects WHERE code = 'MYX-DEMO-001'").fetchone()
    if existing:
        return {"seeded": False, "message": "Demo dataset MYX-DEMO-001 already exists.", "project_id": existing["id"]}

    beast = get_role_by_slug(conn, "beast")
    shuri = get_role_by_slug(conn, "shuri")
    strange = get_role_by_slug(conn, "doctor-strange")
    spiderman = get_role_by_slug(conn, "spider-man")
    vision = get_role_by_slug(conn, "vision")
    daredevil = get_role_by_slug(conn, "daredevil")
    winter_soldier = get_role_by_slug(conn, "winter-soldier")
    living_tribunal = get_role_by_slug(conn, "living-tribunal")
    war_machine = get_role_by_slug(conn, "war-machine")

    # 1. Sample Project Intake (clearly labeled DEMO DATA)
    proj = create_project_intake(
        conn,
        actor=ZAK_ACTOR,
        is_demo=True,
        payload={
            "code": "MYX-DEMO-001",
            "work_type": "project",
            "title": "[DEMO] Client Onboarding & Portal Redesign",
            "requestor": "Zak (Demo Dataset)",
            "stakeholders_summary": "Zak (Owner), Operations Lead, Pilot Client Advisory Group",
            "problem_statement": "Client onboarding takes 6 manual handoffs across spreadsheets and email, causing lost requirements and inconsistent delivery timelines.",
            "desired_outcome": "A structured, mobile-friendly onboarding portal with traceable brief capture, status milestones, and verified sign-off.",
            "context_notes": "DEMO DATA ONLY — Seeded to demonstrate MYXMEN end-to-end operating records.",
            "scope_summary": "Intake form, brief validation checklist, milestone tracker, and exportable client handover summary.",
            "constraints": "Zero paid external SaaS dependencies in v1; must run cleanly on mobile and desktop browsers.",
            "exclusions": "Automated billing/invoicing, external CRM sync, and live WhatsApp alerts (deferred to Phase 2).",
            "target_users": "Project sponsors, account leads, and delivery coordinators.",
            "target_timing": "4-week bounded pilot",
            "known_dependencies": "Approval of baseline scope and data privacy boundaries by Zak.",
            "data_sensitivity": "internal",
            "risk_indicators": "Scope creep into billing automation; mobile form usability on narrow screens.",
            "priority": "high",
        },
    )
    pid = proj["id"]

    update_project_definition(
        conn,
        project_id=pid,
        actor=SIRFARAZ_ACTOR,
        payload={
            "operating_stage": "approve",
            "status": "Ready for Planning",
            "reason": "Demo project moved through clarification into planning and baseline approval.",
        },
    )
    update_project_definition(
        conn,
        project_id=pid,
        actor=SIRFARAZ_ACTOR,
        payload={
            "operating_stage": "produce",
            "status": "Planned",
            "reason": "Milestones and initial specialist assignments created by Sirfaraz.",
        },
    )

    create_stakeholder(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "name": "Zak", "role_title": "Owner / Executive Sponsor", "decision_authority": "final_approval",
    })
    create_stakeholder(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "name": "Pilot Client Representative (Demo)", "role_title": "External Reviewer", "decision_authority": "consulted",
    })

    # Requirements
    create_requirement(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "req_type": "functional",
        "title": "Structured Client Brief Intake",
        "description": "Capture client objective, scope, exclusions, constraints, and target delivery window.",
        "acceptance_criteria": "Submitting a brief validates mandatory fields and persists an immutable intake record.",
        "priority": "critical",
        "status": "approved",
    })
    create_requirement(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "req_type": "non_functional",
        "title": "Mobile-First Ergonomics (393px viewport)",
        "description": "All forms and review queues must operate without horizontal scroll on Pixel 7 Pro viewport.",
        "acceptance_criteria": "Zero horizontal overflow at 393px width and all primary controls >= 44px touch target.",
        "priority": "high",
        "status": "approved",
    })
    create_requirement(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "req_type": "exclusion",
        "title": "Exclude Automated Invoicing & External Messaging",
        "description": "Billing integrations and live WhatsApp/Teams notifications are explicitly out of scope for v1.",
        "acceptance_criteria": "No external payment or messaging credentials are requested or active in v1.",
        "priority": "medium",
        "status": "approved",
    })

    # Assumptions & Discovery Evidence
    create_assumption(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "statement": "Onboarding teams can review briefs asynchronously before scheduling a live call.",
        "clarification_question": "Does the pilot client require live sign-off meetings for every minor scope update?",
        "confidence": "medium",
        "validation_plan": "Confirm during kickoff governance meeting with Zak.",
        "owner_role_id": beast["id"],
    })
    create_discovery_evidence(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "title": "[DEMO] Current Onboarding Handoff Time Audit",
        "epistemic_type": "human_supplied",
        "summary": "Owner-supplied baseline indicates 6 manual spreadsheet/email handoffs averaging 4.5 business days.",
        "source_reference": "Internal operational walkthrough notes (Demo)",
        "author_role_id": beast["id"],
    })

    # Milestones
    m1 = create_milestone(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "code": "M1",
        "title": "Discovery, Requirements & Governance Audit",
        "description": "Validate brief completeness, lock requirements, and audit governance alignment.",
        "exit_criteria": "Beast gap audit and Living Tribunal governance check reviewed; Zak approves baseline.",
        "sequence_order": 1,
        "status": "In Progress",
    })
    m2 = create_milestone(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "code": "M2",
        "title": "Portal Implementation & Independent QA",
        "description": "Build responsive onboarding screens, run security & QA verification, prepare release.",
        "exit_criteria": "Daredevil QA and Winter Soldier security checks pass with zero open release blockers.",
        "sequence_order": 2,
        "status": "Planned",
    })

    # Work Items with independent reviewers and dependency chain
    wi1 = create_work_item(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "milestone_id": m1["id"],
        "title": "Run Requirements & Intake Completeness Audit",
        "objective": "Verify that scope, exclusions, assumptions, and testable acceptance criteria satisfy Gate B.",
        "rationale": "Prevents downstream engineering rework caused by ambiguous briefs.",
        "owner_role_id": beast["id"],
        "reviewer_role_id": shuri["id"],
        "priority": "high",
        "status": "Ready",
        "acceptance_criteria": "Structured gap analysis artifact produced and independently verified by Shuri.",
        "expected_artifacts": "Requirements Gap Analysis Report",
        "estimate_hours": 3,
    })
    wi2 = create_work_item(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "milestone_id": m1["id"],
        "title": "Verify Authority & Governance Baseline",
        "objective": "Confirm command hierarchy integrity, zero self-approvals, and decision audit coverage.",
        "owner_role_id": living_tribunal["id"],
        "reviewer_role_id": daredevil["id"],
        "priority": "high",
        "status": "Ready",
        "acceptance_criteria": "Independent governance audit report logged with zero unresolved breaches.",
        "expected_artifacts": "Governance Audit Report",
        "estimate_hours": 2,
    })
    wi3 = create_work_item(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "milestone_id": m2["id"],
        "title": "Build Responsive Mobile Onboarding UI",
        "objective": "Implement intake form and status tracker usable at 393px phone width and desktop screens.",
        "owner_role_id": spiderman["id"],
        "reviewer_role_id": daredevil["id"],
        "priority": "high",
        "status": "Planned",
        "acceptance_criteria": "Zero horizontal overflow at 393px; all buttons >= 44px; verified by Daredevil.",
        "expected_artifacts": "Responsive UI Components & Viewport Test Notes",
        "depends_on_ids": [wi1["id"]],
        "estimate_hours": 8,
    })
    wi4 = create_work_item(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "milestone_id": m2["id"],
        "title": "Security & Secret Hygiene Review",
        "objective": "Scan project artifacts and config for exposed secrets and unmitigated security risks.",
        "owner_role_id": winter_soldier["id"],
        "reviewer_role_id": strange["id"],
        "priority": "critical",
        "status": "Planned",
        "acceptance_criteria": "Zero hardcoded secret matches and documented LAN auth boundary.",
        "expected_artifacts": "Security Baseline Report",
        "depends_on_ids": [wi3["id"]],
        "estimate_hours": 4,
    })

    # Run a REAL deterministic local Beast analyzer + independent Shuri review on WI-001!
    run1 = start_specialist_run(
        conn,
        settings=settings,
        work_item_id=wi1["id"],
        actor=SIRFARAZ_ACTOR,
        execution_mode="deterministic_local",
    )
    review_specialist_run(
        conn,
        run_id=run1["id"],
        actor=SIRFARAZ_ACTOR,
        verdict="approved",
        review_notes="Shuri independent review: Gap audit accurately captures open assumption and confirms requirements pass Gate B.",
        reviewer_role_id=shuri["id"],
    )

    # Also package a manual Context Package on WI-003 so user sees Manual vs Deterministic Local clearly
    start_specialist_run(
        conn,
        settings=settings,
        work_item_id=wi3["id"],
        actor=SIRFARAZ_ACTOR,
        execution_mode="manual",
    )

    # Decision + Pending Zak Approval Request (8-point decision-ready brief)
    dec1 = create_decision(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "decision_class": "major_scope_change",
        "statement": "Lock Phase 1 Portal Baseline excluding automated invoicing and external WhatsApp messaging.",
        "context": "Client advisory group asked about automated invoices; keeping Phase 1 strictly focused ensures a reliable 4-week pilot.",
        "options": [
            "Option A (Recommended): Lock Phase 1 to intake, milestones, and handover export; defer invoicing to Phase 2.",
            "Option B: Add invoicing now (+3 weeks, external payment gateway risk and compliance review).",
        ],
        "recommendation": "Approve Option A to protect delivery discipline and zero external financial risk.",
        "affected_items": "WI-001, WI-003, WI-004",
        "revisit_trigger": "After successful completion of 4-week pilot and Zak handover acceptance.",
    })
    create_approval_request(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "decision_id": dec1["id"],
        "approval_type": "project_baseline",
        "title": "[DEMO] Approve Phase 1 Baseline Scope for Client Onboarding Portal",
        "what_is_needed": "Owner authorization to commit the Phase 1 project baseline (intake, milestones, handover export) and defer billing integrations.",
        "why_now": "Discovery and Beast gap audit are verified; engineering (WI-003) requires baseline authorization before production build.",
        "options_summary": "A: Lock focused Phase 1 baseline (4 weeks, zero external spend). B: Expand scope to include billing/WhatsApp (+3+ weeks, external accounts).",
        "tradeoffs": "Option A delivers faster with lower risk but keeps invoicing manual during pilot. Option B adds external regulatory/security surface.",
        "supporting_evidence": "Beast Requirements Gap Audit (Run #1, verified by Shuri) and 3 approved requirements.",
        "delay_impact": "WI-003 frontend build remains paused awaiting baseline sign-off.",
        "option_risks": "Option A risk: minor stakeholder disappointment if invoicing is expected early (mitigated by explicit exclusions). Option B risk: schedule slip and financial compliance liability.",
        "exact_authorization": "Authorizes Sirfaraz to proceed with Milestone M2 production work items within the documented Phase 1 exclusions.",
        "required_tier": "OWNER",
    })

    # Risks
    create_risk(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "description": "Mobile browser viewport overflow or sub-44px controls degrade field usability on Pixel 7 Pro.",
        "category": "product_user_harm",
        "likelihood": "medium",
        "impact": "high",
        "evidence_uncertainty": "Requires physical phone verification in addition to 393px Playwright checks.",
        "mitigation": "Enforce mobile-first CSS tokens, bottom thumb-zone navigation, and automated viewport tests.",
        "contingency": "Provide simplified single-column fallback layout.",
        "owner_role_id": spiderman["id"],
        "acceptance_authority": "Zak",
    })
    create_risk(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "description": "Local LAN exposure without PIN authentication could permit unauthorized network access.",
        "category": "security_privacy",
        "likelihood": "low",
        "impact": "high",
        "evidence_uncertainty": "Mitigated in code by fail-closed LAN PIN gate.",
        "mitigation": "Default to 127.0.0.1 loopback; require >=8-char MYXMEN_OWNER_PIN on non-loopback binds.",
        "contingency": "Use SSH port forwarding instead of LAN exposure.",
        "owner_role_id": winter_soldier["id"],
        "acceptance_authority": "Zak",
    })

    # Quality Gates & Honest Verifications
    evaluate_quality_gate(
        conn, project_id=pid, gate_code="A", actor=SIRFARAZ_ACTOR,
        status="passed", evidence_notes="Intake record captures objective, problem, constraints, exclusions, and sensitivity.",
        reviewer_role_id=beast["id"],
    )
    evaluate_quality_gate(
        conn, project_id=pid, gate_code="B", actor=SIRFARAZ_ACTOR,
        status="passed", evidence_notes="Beast deterministic gap audit approved independently by Shuri.",
        reviewer_role_id=shuri["id"],
    )
    record_verification(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "work_item_id": wi1["id"],
        "category": "requirement_traceability",
        "title": "Requirements & Acceptance Criteria Traceability Check",
        "verifier_role_id": daredevil["id"],
        "outcome": "passed",
        "defect_severity": "none",
        "command_or_method": "Deterministic Beast audit + Shuri independent review",
        "evidence_summary": "All 3 baseline requirements have measurable acceptance criteria and explicit exclusions.",
    })
    record_verification(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "work_item_id": wi3["id"],
        "category": "accessibility_review",
        "title": "Physical Pixel 7 Pro Ergonomics Check",
        "verifier_role_id": daredevil["id"],
        "outcome": "not_run",
        "defect_severity": "none",
        "command_or_method": "Awaiting manual verification on physical Pixel 7 Pro",
        "evidence_summary": "Honestly marked not_run until WI-003 implementation completes and is verified on hardware.",
    })

    # Sample Artifact
    create_artifact(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "work_item_id": wi1["id"],
        "title": "[DEMO] Phase 1 Architecture & Scope Brief",
        "artifact_type": "specification",
        "content": "Scope: Intake, milestone tracking, handover dossier.\nExclusions: Invoicing, live WhatsApp/Teams.\nAuthority: Zak (Owner) -> Sirfaraz (Commander).",
        "author_role_id": strange["id"],
        "author_name": "Doctor Strange",
    })

    # Sample Meeting with confirmed decisions and an open action ready to convert!
    mtg = create_meeting(conn, project_id=pid, actor=SIRFARAZ_ACTOR, payload={
        "title": "[DEMO] Pilot Scope & Governance Alignment Review",
        "justification_type": "high_impact_decision",
        "purpose": "Align on Phase 1 exclusions and clarify pilot client sign-off cadence.",
        "scheduled_at": utc_now(),
        "timezone": "UTC",
        "participants": [
            {"name": "Zak", "role": "Owner", "authority": "final_decision"},
            {"name": "Sirfaraz", "role": "Central Commander", "authority": "operational_commander"},
            {"name": "Shuri", "role": "Product Manager", "authority": "advisor"},
        ],
        "agenda": "1. Confirm Phase 1 exclusions\n2. Review Beast gap audit\n3. Assign handover checklist owner",
        "relevant_docs": "MYX-DEMO-001 Brief, Run #1 Gap Audit",
    })
    record_meeting_notes(conn, meeting_id=mtg["id"], actor=SIRFARAZ_ACTOR, payload={
        "discussion_summary": "Reviewed Phase 1 scope boundaries. Confirmed automated invoicing stays deferred to avoid payment/regulatory risk.",
        "notes_provenance": "human_notes",
        "decisions_summary": "Proceed with bounded 4-week pilot; prepare War Machine release checklist template early.",
        "unresolved_questions": "Confirm preferred LAN vs SSH access pattern for mobile demo review.",
        "risks_objections": "Stakeholder requested clear visibility on what is deferred to Phase 2.",
    })
    confirm_meeting_decisions(
        conn, meeting_id=mtg["id"], actor=ZAK_ACTOR,
        confirmation_notes="Zak confirmed Phase 1 boundaries and authorized follow-up action item creation.",
    )
    add_meeting_action(conn, meeting_id=mtg["id"], actor=SIRFARAZ_ACTOR, payload={
        "title": "Draft Phase 1 Release Rollback & Handover Checklist",
        "description": "Prepare War Machine rollback procedure and handover inventory template prior to Gate F.",
        "owner_role_id": war_machine["id"],
        "due_date": "2026-12-15",
    })

    # 2. Sample Single Feature Request (clearly labeled DEMO DATA)
    ftr = create_project_intake(
        conn,
        actor=SIRFARAZ_ACTOR,
        is_demo=True,
        payload={
            "code": "MYX-DEMO-002",
            "work_type": "feature",
            "parent_project_id": pid,
            "title": "[DEMO] One-Click Portable Markdown Handover Export",
            "requestor": "Zak (Demo Dataset)",
            "problem_statement": "Stakeholders need an offline-readable handover summary without opening the database.",
            "desired_outcome": "Export any project's complete brief, decisions, risks, tests, and limitations as portable Markdown or JSON.",
            "scope_summary": "Add JSON and Markdown export endpoints and download triggers in Project Workspace.",
            "constraints": "Zero vendor lock-in; pure standard library generation.",
            "exclusions": "PDF binary rendering via headless browser.",
            "priority": "medium",
        },
    )
    create_work_item(conn, project_id=ftr["id"], actor=SIRFARAZ_ACTOR, payload={
        "title": "Implement JSON & Markdown Export Endpoints",
        "objective": "Provide portable project bundle export endpoints for lock-in-free records.",
        "owner_role_id": vision["id"],
        "reviewer_role_id": daredevil["id"],
        "priority": "medium",
        "status": "Ready",
        "acceptance_criteria": "Export returns valid JSON schema and clean Markdown dossier containing all project entities.",
    })

    record_audit(
        conn,
        actor=SIRFARAZ_ACTOR,
        entity_type="system_seed",
        entity_id="demo_v1",
        action="seed_demo_data",
        reason="Seeded clearly labeled [DEMO DATA] sample project and feature request",
        details={"project_ids": [pid, ftr["id"]]},
    )
    return {"seeded": True, "project_ids": [pid, ftr["id"]], "message": "Demo dataset seeded (MYX-DEMO-001, MYX-DEMO-002)."}


def clear_demo_data(conn: sqlite3.Connection, *, actor: ActorContext) -> dict[str, Any]:
    """Delete only records marked as is_demo=1, preserving all real owner projects."""
    demo_rows = conn.execute("SELECT id, code FROM projects WHERE is_demo = 1").fetchall()
    removed = [r["code"] for r in demo_rows]
    with transaction(conn):
        conn.execute("DELETE FROM projects WHERE is_demo = 1")
        record_audit(
            conn,
            actor=actor,
            entity_type="system_seed",
            entity_id="demo_v1",
            action="clear_demo_data",
            reason=f"Cleared {len(removed)} demo project(s)",
            details={"removed_codes": removed},
        )
    return {"removed_count": len(removed), "removed_codes": removed}
