# MYXMEN Product Requirements Document (PRD)

**Status:** Active (v1.0 Delivery Baseline)  
**Controlling Mandate:** `docs/ANTIGRAVITY_HANDOFF/AUTONOMOUS_BUILD_AND_DEVICE_RUN.md`  
**Owner:** Zak (The One Above All)  
**Central Operating Commander:** Sirfaraz (Nick Fury)

---

## 1. Foundation Review & Contradiction Resolution

All 18 baseline repository markdown files (`README.md`, `docs/01`–`docs/11`, and `docs/ANTIGRAVITY_HANDOFF/*`) were inspected prior to implementation.

### Link validation
- 29 internal relative markdown links checked across 18 files: **29 valid, 0 broken**.

### Contradictions identified and resolved
1. **Planning-only gate vs. full autonomous build**
   - *Conflict:* Root `README.md` (lines 62–66), `docs/ANTIGRAVITY_HANDOFF/INITIAL_DELIVERABLES.md` (line 3), and `docs/10-initial-roadmap.md` (line 133) contain earlier wording requesting a stop after planning.
   - *Resolution:* `AUTONOMOUS_BUILD_AND_DEVICE_RUN.md`, `START_HERE_PROMPT.md`, `EXECUTION_INSTRUCTIONS.md`, and `docs/ANTIGRAVITY_HANDOFF/README.md` explicitly supersede the planning-only gate and authorize full execution through Milestone 6 (subject to owner-reserved permission boundaries). Root `README.md` will be updated at completion to reflect actual built state.
2. **Central Commander naming (`Nick Fury` vs. `Sirfaraz`)**
   - *Conflict:* `docs/04-organization-and-departments.md` lists `Nick Fury` under Executive Operations while referencing `Sirfaraz` as central commander.
   - *Resolution:* `docs/05-marvel-role-mapping.md` establishes canonically that **Sirfaraz** is the central operating commander identity represented by the Marvel role **Nick Fury**, reporting directly to **Zak** (**The One Above All**). The database enforces a strict singleton Owner and singleton Commander.
3. **33 organizational identities vs. Phase 1 agent count**
   - *Conflict:* `docs/04`–`docs/05` list 33 organizational identities (1 Owner, 1 Central Commander, 31 specialists across 8 departments), while `docs/10` instructs not to build every role as an autonomous agent initially.
   - *Resolution:* All 33 canonical identities and 8 departments are seeded in the Role Registry with explicit capabilities, boundaries, reporting hierarchy, and **honest execution-mode badges** (`manual`, `deterministic_local`, `mock_demo`, `openai_compatible_disabled`). Automated execution is implemented only where real and verifiable; manual human-operated workflows remain first-class.
4. **No duplicate planning documents**
   - *Resolution:* Rather than producing 8 overlapping planning reports from the superseded `INITIAL_DELIVERABLES.md`, Milestone 0 consolidates requirements, architecture decisions, implementation plan, and risk tracking into four concise, non-overlapping source-of-truth files (`PRD.md`, `DECISION_LOG.md`, `IMPLEMENTATION_PLAN.md`, `RISK_REGISTER.md`).

---

## 2. Product Summary & Target Operators

MYXMEN is a standalone, local-first, human-governed digital production company operating system. It is **not** a generic chatbot, **not** a decorative status mockup, and **not** merged into ZEDCU or Project OS.

### Target operators
1. **Zak (Owner / Ultimate Authority):** Sets direction, reviews decision-ready approval requests, approves scope/budget/risk/release/delivery acceptance, pauses/resumes/stops work, confirms material meeting decisions.
2. **Sirfaraz (Central Operating Commander):** Coordinates intake, clarification, planning, work assignments, context packaging, escalation handling, conflict resolution, and operational briefings.
3. **Specialists & Independent Reviewers (operated manually, via deterministic local analyzers, or optional future model adapters):** Execute bounded tasks using packaged context, submit structured outputs + evidence, and undergo independent review (never self-approving).
4. **External Stakeholders / Collaborators (recorded locally in v1.0):** Participate in documented meetings and review briefs; external communication integrations (WhatsApp, Teams, Email) remain pending owner credentials and authorization.

---

## 3. Core End-to-End Lifecycle Requirements

| # | Lifecycle Capability | Required Functional Behavior |
|---|---|---|
| R1 | **Project & Feature Intake** | Create standalone `project` or bounded `feature` requests capturing requestor, stakeholders, desired outcome, problem/opportunity, context, constraints, exclusions, target users, timing, dependencies, and sensitivity/risk indicators. |
| R2 | **Clarification, Discovery & Definition** | Track clarification questions, assumptions register (status & validation), discovery evidence tagged by epistemic class (`verified_fact`, `source_backed`, `human_supplied`, `hypothesis`, `assumption`, `unknown`), functional & non-functional requirements, and testable acceptance criteria. |
| R3 | **Planning & Work Breakdown** | Create milestones and work items adhering to the full Work Item Contract (ID, parent, objective, rationale, scope, exclusions, inputs, responsible role, independent reviewer role, dependencies with cycle checks, priority, controlled 17-state status vocabulary, acceptance criteria, risk level, expected artifacts). |
| R4 | **Sirfaraz Command & Authority Enforcement** | Data model and service logic enforce: exactly 1 Owner (Zak), exactly 1 Commander (Sirfaraz), all specialists report to Sirfaraz, Living Tribunal provides independent oversight without command authority, `reviewer != owner` (no self-approval), and Zak-only authorization on reserved decision classes and emergency pause/stop controls. |
| R5 | **Specialist Workflow & Coordination** | Role registry with responsibilities, boundaries, and prohibited actions; Sirfaraz assignment contract & structured Context Package generator (JSON/Markdown); structured specialist submission; independent review & revision cycles; explicit failure/timeout/retry/escalation/blocked workflows; unmistakable execution-mode labels (`manual`, `deterministic_local`, `mock_demo`, `openai_compatible_disabled`). |
| R6 | **Decision, Approval & Risk Registers** | Append-oriented Decision Log (context, options, tradeoffs, recommendation, owner, status, rationale, revisit trigger, supersede chain); Decision-Ready Human Approval Queue (8-point brief per `docs/07` §5); Risk Register (8 categories, likelihood, impact, evidence, mitigation, contingency, owner, escalation, acceptance authority, status). |
| R7 | **Human Collaboration & Meetings** | Meeting request with justification discipline, agenda, participants & decision authority, notes (explicitly distinguishing human notes from summaries; never claiming verified transcript), objections/risks, explicit human confirmation of material decisions, one-click conversion of action items into assigned work items, and pluggable communication adapter status (Local Inbox active; WhatsApp/Teams/Email stubbed as pending). |
| R8 | **Quality, Verification, Release & Handover** | Quality Gates A–G; independent verification & test records using honest 6-state outcomes (`passed`, `failed`, `blocked`, `not_run`, `not_applicable`, `inconclusive` — missing evidence never converts to pass); Release Readiness checker enforcing all 6 release blockers (`docs/08` §8) + rollback plan; Final Handover package & controlled Project Closure (`docs/02` §9). |
| R9 | **Observability, Audit & Portability** | Immutable append-only audit log for every consequential action (actor, timestamp, entity, action, reason, before/after summary); honest operational metrics; local SQLite hot backup & verified restore; portable JSON & Markdown project exports; zero secrets in Git. |
| R10 | **Cross-Device Operation** | Reproducible from GitHub on (1) Dell Latitude 5420 running Linux Mint and (2) Google Pixel 7 Pro running Android with Termux and Debian PRoot. Responsive PWA usable at 393px mobile width (44px+ touch targets, bottom thumb-zone nav, crisp light theme) and 1366px–1440px laptop screens. Safe opt-in LAN access with PIN/passphrase authentication and firewall documentation. |

---

## 4. Explicit v1.0 Exclusions & Pending Integrations

The following are intentionally excluded or stubbed pending owner authorization and credentials:
- Live WhatsApp, Microsoft Teams, or SMTP/Email sending (cleanly represented as `PENDING — NOT CONFIGURED` adapter stubs).
- Live paid LLM API calls (an optional OpenAI-compatible HTTP adapter is included for future local Ollama or owner-configured endpoints, disabled by default with `$0.00` spend guarantee).
- Multi-user cloud hosting, OAuth/SSO, or production cloud deployment.
- Audio/video call recording or automated voice transcription.
- Integration with ZEDCU or Project OS.

---

## 5. Non-Functional & Quality Requirements

- **Persistence:** SQLite WAL database on local disk with foreign keys enabled and idempotent numbered migrations; all records survive full server restarts.
- **Security Baseline:** Defaults to loopback (`127.0.0.1`). Binding to non-loopback interfaces (`0.0.0.0`) requires an explicit local Owner Passphrase/PIN via environment variable (fail-closed if unset). HttpOnly/SameSite session tokens, input validation, HTML escaping against XSS, zero secrets in repository.
- **Performance & Mobile Ergonomics:** Zero native compilation on Android Termux/PRoot, low memory footprint (<100MB RSS typical), responsive UI with zero horizontal overflow at `393×851` and `1366×768`, WCAG AA contrast, keyboard accessible, loading/empty/success/error/blocked states everywhere.
- **Honest Verification:** Automated unit, integration, governance-invariant, backup/restore, and headless browser E2E tests executed and reported truthfully; physical Pixel 7 Pro verification steps explicitly separated as manual user checks if the physical phone is not connected to this environment.
