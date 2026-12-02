# MYXMEN Implementation Plan (Milestones 0–6)

**Controlling Mandate:** `docs/ANTIGRAVITY_HANDOFF/AUTONOMOUS_BUILD_AND_DEVICE_RUN.md`  
**Target Branch:** `main` (incremental, verified commits per milestone)

---

## Milestone Dependency Graph

`M0 (Baseline & Decisions)` -> `M1 (App Foundation & Persistence)` -> `M2 (Core Company Operations)` -> `M3 (Specialist Workflow & Coordination)` -> `M4 (Human Collaboration & Meetings)` -> `M5 (Quality, Release, Handover & Tests)` -> `M6 (Cross-Device Packaging, Browser QA & Final Handover)`

---

## Detailed Milestone Breakdown

### Milestone 0: Repository Baseline & Execution Plan
- **Tasks:**
  - M0.1: Inspect repository files, branches, git history, and validate all markdown links.
  - M0.2: Resolve documentation contradictions and publish consolidated `docs/product/PRD.md`.
  - M0.3: Document technology comparison, conceptual data model, and ADRs in `docs/architecture/DECISION_LOG.md`.
  - M0.4: Publish unified `docs/planning/IMPLEMENTATION_PLAN.md` and `docs/planning/RISK_REGISTER.md`.
- **Acceptance Criteria:** Zero broken links; contradictions documented and resolved; all architectural decisions recorded once; ready to start coding immediately.

### Milestone 1: Usable Application Foundation
- **Tasks:**
  - M1.1: Create `src/myxmen/` package structure, `pyproject.toml`, `.env.example`, `.gitignore`.
  - M1.2: Implement SQLite WAL connection manager and ordered idempotent schema migrations (`migrations.py`) covering all core organizational, project, workflow, governance, collaboration, and audit tables with DB-level governance invariants.
  - M1.3: Implement organization/department/33-role seed + clearly labeled `[DEMO DATA]` seed (`seed.py`).
  - M1.4: Implement authority guard (`domain/governance.py`), audit service (`services/audit_service.py`), local owner session auth (with fail-closed PIN check on LAN bind), and core HTTP API + CLI (`serve`, `init`, `seed-demo`, `doctor`).
  - M1.5: Implement responsive PWA shell (`web/index.html`, `web/manifest.webmanifest`, `web/sw.js`, `web/styles/app.css`, `web/js/app.js`) with laptop sidebar + mobile bottom thumb-zone navigation (44px+ touch targets, light theme).
- **Acceptance Criteria:** App launches cleanly, persists created projects across full server restart, enforces Zak/Sirfaraz hierarchy and audit logging, and passes M1 automated tests.

### Milestone 2: Core Company Operations
- **Tasks:**
  - M2.1: Complete Project & Feature intake, clarification, discovery evidence (6 epistemic classes), requirements, assumptions, and acceptance criteria APIs & UI.
  - M2.2: Complete Milestones, Work Items (full Work Item Contract, 17 controlled statuses, dependency cycle detection, Sirfaraz assignment contract) APIs & UI.
  - M2.3: Complete Decision Register (append-oriented supersede chain), Approval Queue (8-point decision-ready brief), Risk Register (11 fields, 8 categories), Artifacts/Evidence, and Activity/Audit History APIs & UI.
- **Acceptance Criteria:** A project moves end-to-end from intake -> definition -> planned milestones/tasks -> pending & approved Zak decisions with full traceability.

### Milestone 3: Specialist Workflow & Coordination
- **Tasks:**
  - M3.1: Build Role Registry inspector with explicit boundaries, prohibited actions, reporting line to Sirfaraz, and honest execution-capability badges.
  - M3.2: Build Sirfaraz Context Package generator (structured JSON & copyable Markdown) per work item.
  - M3.3: Implement Specialist Execution Engine with 4 explicitly labeled modes (`manual`, `deterministic_local` analyzers for Beast/Daredevil/Winter Soldier/War Machine/Living Tribunal, `mock_demo` failure/timeout/retry harness, and disabled `openai_compatible` stub).
  - M3.4: Implement Specialist Submission, Independent Review (`reviewer != owner`), Revision loop (`Changes Requested`), Failure/Timeout/Retry, Escalation to Sirfaraz, and Blocked Task workflows.
- **Acceptance Criteria:** End-to-end specialist workflows execute reliably in both manual and deterministic local modes, enforce independent review, and handle timeout/retry/escalation/blocked states cleanly.

### Milestone 4: Human Collaboration
- **Tasks:**
  - M4.1: Implement Meeting Requests (justification discipline), Agendas, Participants & Decision Authority, Notes (human notes provenance), Objections, and Material Decision Confirmation.
  - M4.2: Implement one-click conversion of Meeting Action Items into assigned MYXMEN work items.
  - M4.3: Implement Owner Control Deck: Approve, Reject, Request Clarification, Pause Work, Resume Work, and Emergency Stop (enforcing Zak authority).
  - M4.4: Implement Communication Adapter Registry (`LocalInboxAdapter` active; `WhatsApp`, `Teams`, `Email` explicitly badged `PENDING — NOT CONFIGURED`).
- **Acceptance Criteria:** A meeting can be created, documented, confirmed for material decisions, and converted into assigned work items; pause/resume/stop controls enforce owner authority and reflect immediately across the workspace.

### Milestone 5: Quality, Release, Backup & Handover
- **Tasks:**
  - M5.1: Implement Quality Gates A–G, Independent Verification & Test Records (honest 6-state outcomes; `verifier != owner`), and Release Readiness Engine (deterministic enforcement of all 6 release blockers + rollback plan).
  - M5.2: Implement Final Handover Package generator, Controlled Project Closure (`docs/02` §9), and Portable JSON + Markdown Project Export.
  - M5.3: Implement SQLite online Backup & Verified Restore (`backup.sh`, `restore.sh`, UI + CLI) with SHA-256 checksums and pre-restore safety snapshot.
  - M5.4: Implement comprehensive automated test suite (unit, API integration, persistence-across-restart, governance invariants, release blocker enforcement, specialist workflows, meeting-to-action conversion, backup/restore) + static build verification (`scripts/check.sh`, `scripts/build.sh`).
- **Acceptance Criteria:** All automated tests and build checks pass; a sample project completes intake through verified release and accepted handover with exportable evidence and verified backup/restore.

### Milestone 6: Cross-Device Packaging, Browser QA & Final Handover
- **Tasks:**
  - M6.1: Write exact, environment-separated operational guides:
    - `docs/operations/LAPTOP_LINUX_MINT.md` (Dell Latitude 5420)
    - `docs/operations/ANDROID_PIXEL7PRO_TERMUX.md` (Android / Native Termux / Debian PRoot separated)
    - `docs/operations/BACKUP_RESTORE_AND_LAN.md` (Backup, restore, update, reset, LAN firewall & SSH tunneling, troubleshooting)
  - M6.2: Run real clean-setup verification (`git clone` into isolated clean directory, run documented setup/start/seed/doctor/backup/restore commands).
  - M6.3: Run real headless browser Playwright E2E tests at both **Laptop (1366×768)** and **Pixel 7 Pro (393×851)** viewports, inspecting rendered screenshots for visual polish, 44px+ touch targets, zero console errors, and zero horizontal overflow.
  - M6.4: Update root `README.md` to match actual built system, verify zero secrets committed, push clean commits to `main`, and deliver Final Delivery Report.
- **Acceptance Criteria:** Every item in `ACCEPTANCE_CHECKLIST.md` and the Mandate Definition of Done is verified with real command output, clearly separating tested items from manual physical-phone verification steps.
