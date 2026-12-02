# MYXMEN Architecture Decision Log & Conceptual Data Model

This document records settled architecture decisions for MYXMEN v1.0 once, with alternatives evaluated against explicit criteria. Do not reopen these decisions without new evidence, a failed test, or a material requirement change.

---

## ADR-001: Cross-Device Runtime & Storage Architecture

- **Date:** 2026-12-02
- **Status:** Accepted
- **Owner / Approver:** Reversible implementation decision under `AUTONOMOUS_BUILD_AND_DEVICE_RUN.md`

### Problem
MYXMEN must clone cleanly from GitHub and run reliably on:
1. **Dell Latitude 5420 (Linux Mint, x86_64 glibc)**
2. **Google Pixel 7 Pro (Android aarch64 — native Termux Bionic libc and Debian PRoot glibc)**
without assuming Docker, without fragile native C++/Rust builds under PRoot/Bionic, and with durable relational persistence, automated testing, and a fast responsive UI.

### Alternatives Evaluated
| Option | Laptop (Linux Mint) | Android Termux (Bionic ARM64) | Android Debian PRoot (Glibc ARM64) | Durability & Simplicity | Verdict |
|---|---|---|---|---|---|
| **Option A (Selected): Python 3.10+ Stdlib Server (`ThreadingHTTPServer` + built-in `sqlite3` WAL) + Modular Vanilla ES2022/CSS3 PWA** | Preinstalled `python3` + `libsqlite3`; zero external runtime dependencies. | `pkg install python git`; native Bionic ARM64 `sqlite3`; ~30MB RAM; zero compilation. | `apt install python3 git`; native Glibc ARM64; zero `ptrace` C++/Rust build overhead. | Real ACID SQLite WAL, foreign keys, hot online backup API, zero dependency drift. | **Selected** |
| **Option B: Node.js + TypeScript + `sql.js` (WASM) + Vanilla PWA** | Requires Node 20/22 LTS (Mint default apt can lag). | Works via `pkg install nodejs-lts`, but `sql.js` rewrites entire DB file on save rather than WAL. | Works, requires `npm ci` over network. | Good, but higher setup variance and weaker SQLite concurrency than native C `sqlite3`. | Rejected |
| **Option C: Node.js + React + Vite + `better-sqlite3`** | Requires Node LTS + `build-essential`. | **High failure risk:** `better-sqlite3` (`node-gyp` C++) and Vite (`esbuild`/`rollup`) frequently fail on `android-arm64` Bionic. | Very slow C++ compilation under PRoot `ptrace`. | Heavy `node_modules` and high Termux breakage risk. | Rejected |
| **Option D: FastAPI + Pydantic v2 + SQLite** | Good with venv. | **Failure risk:** `pydantic-core` requires Rust compilation on Termux when prebuilt Bionic wheels are absent. | Works with Debian wheels, slower install. | Unnecessary dependency fragility for local control plane. | Rejected |

### Decision & Exit Strategy
Build the MYXMEN backend as a cleanly layered Python 3.10+ package (`src/myxmen/`) using standard library primitives (`sqlite3`, `http.server.ThreadingHTTPServer`, `json`, `hashlib`, `hmac`, `secrets`, `urllib.request`, `unittest`) with **zero mandatory third-party runtime packages**, serving a modular ES2022 + Vanilla CSS Progressive Web App (`web/`).
- **Migration / Exit Strategy:** Because the REST API (`/api/v1/*`), SQLite relational schema, and service layer are strictly decoupled, the HTTP layer can later be swapped to ASGI/FastAPI or Node/Go, and SQLite can be exported or migrated to PostgreSQL via standard SQL/JSON exports without losing organizational records.

---

## ADR-002: Conceptual & Relational Data Model

- **Status:** Accepted
- **Design Principle:** One source of truth per entity; explicit foreign keys; append-only audit trail; database-level invariants enforcing company governance.

### Core Entities
1. **`departments`** (8 canonical departments from `docs/04`).
2. **`roles`** (33 canonical identities from `docs/05`: `role_tier` in `OWNER`, `COMMANDER`, `SPECIALIST`, `OVERSIGHT`; partial unique indexes enforce **at most 1 `OWNER` (Zak)** and **at most 1 `COMMANDER` (Sirfaraz)**; `reports_to_role_id` enforces command hierarchy; `execution_capability` honestly tags `manual`, `deterministic_local`, `mock_demo`, or `openai_compatible_disabled`).
3. **`projects`** (covers both `project` and `feature` intake types; captures full Intake Contract fields, operating stage `1..11`, controlled status, operational state `active | paused | stopped | closed`, demo flag `is_demo`, pause/stop reason & actor).
4. **`stakeholders`** (linked to projects; captures name, role/title, decision authority, contact preference — no external messaging triggered).
5. **`requirements`** (linked to projects; `req_type` in `functional | non_functional | constraint | exclusion`, priority, status, testable acceptance criteria).
6. **`assumptions`** (linked to projects; statement, confidence, validation plan, status `open | validated | invalidated`, owner role).
7. **`discovery_evidence`** (linked to projects/work items; `epistemic_type` strictly in `verified_fact | source_backed | human_supplied | hypothesis | assumption | unknown`, source reference, sensitivity classification).
8. **`milestones`** (linked to projects; sequence order, exit criteria, target window, status).
9. **`work_items`** (implements full Work Item Contract from `docs/02` §4: unique code `MYX-001`, parent project & optional milestone, objective, rationale, scope, exclusions, required inputs, `owner_role_id`, `reviewer_role_id` with SQL `CHECK (reviewer_role_id IS NULL OR reviewer_role_id != owner_role_id)`, priority, controlled 17-state status, risk level, expected artifacts, assignment contract fields: `assignment_rationale`, `allowed_context`, `prohibited_decisions`, `escalation_trigger`).
10. **`work_item_dependencies`** (directed edges `work_item_id -> depends_on_item_id` with unique pair constraint and service-layer cycle prevention).
11. **`specialist_runs`** (tracks specialist execution attempts: `work_item_id`, `role_id`, `execution_mode` strictly in `manual | deterministic_local | mock_demo | openai_compatible`, `attempt_number`, `status` in `packaged | running | submitted | in_review | approved | changes_requested | failed | timed_out | escalated | blocked`, packaged context JSON, structured output JSON per `docs/11` §4, independent reviewer verdict, escalation notes).
12. **`artifacts`** (versioned outputs & evidence linked to project/work item/run: title, artifact type, version number, content/location, SHA-256 hash, author role, verification status, sensitivity classification).
13. **`decisions`** (append-oriented Decision Register: code `DEC-001`, decision class from `docs/03` §6, statement, context, options JSON, recommendation, decision owner, required authority `zak | sirfaraz | specialist`, approval status, rationale, revisit trigger, `supersedes_decision_id`).
14. **`approvals`** (Decision-Ready Human Approval Queue implementing all 8 fields from `docs/07` §5: what decision, why now, options, tradeoffs, evidence, delay impact, risk of options, exact scope authorized; linked to project/decision/release; resolved by `Zak` or designated authority with recorded rationale).
15. **`risks`** (implements all 11 fields from `docs/08` §5: description, 8 risk categories, likelihood, impact, evidence/uncertainty, mitigation, contingency, owner role, escalation requirement, acceptance authority, status).
16. **`meetings`** & **`meeting_actions`** (implements `docs/07` §3–4: justification reason, agenda, participants & authority JSON, discussion summary with explicit `notes_provenance` distinguishing human notes vs summary and prohibiting false transcript claims, objections/risks, material decisions & confirmation state, action items convertible directly into `work_items`).
17. **`quality_gates`** (Gates A–G per project with explicit status and sign-off evidence).
18. **`verifications`** (independent test & review checks linked to project/work item: check category, verifier role enforcing `verifier != item owner`, honest 6-state `outcome` in `passed | failed | blocked | not_run | not_applicable | inconclusive`, evidence reference, defect severity).
19. **`releases`** & **`handovers`** (release version, rollback plan, operational readiness notes, blocker evaluation snapshot, required authorization approval ID; final handover inventory, operator instructions, known limitations, open risks disposition, owner closure acceptance).
20. **`audit_events`** (immutable append-only log: timestamp UTC, actor identity, actor role tier, entity type, entity ID, action, reason, detail JSON, chained integrity hash).

---

## ADR-003: Authority & Governance Enforcement

- **Status:** Accepted
- **Decision:** Enforce governance rules at **both** database schema level (constraints & partial unique indexes) and Python domain service level (`src/myxmen/domain/governance.py`), never solely in UI visibility:
  1. Single Owner (`Zak`) and single Central Commander (`Sirfaraz`); attempts to insert another owner/commander or reparent specialists away from Sirfaraz fail with HTTP `403`/`409`.
  2. Specialist self-approval prevention: assigning or recording an independent verification/review where `reviewer_role_id == owner_role_id` fails with HTTP `422`/`403`.
  3. Owner-reserved gates: approving/rejecting `zak`-authority approvals, pausing/resuming/stopping projects, confirming final delivery closure, or waiving security/release exceptions require acting as `Zak` (`OWNER` tier); Sirfaraz or specialist actors receive explicit HTTP `403` explaining the authority boundary.
  4. Release blocker gate: marking a release `ready` or `released` runs a deterministic check against all 6 blockers in `docs/08` §8 and refuses release with structured blocker reasons if any condition fails.
  5. Honest evidence rule: verification outcomes cannot auto-convert `not_run` or `inconclusive` to `passed`.

---

## ADR-004: Honest Specialist Execution Model

- **Status:** Accepted
- **Decision:** Provide four explicitly labeled execution modes on every specialist run so automation, human work, simulation, and future model adapters are never conflated:
  1. **`manual` (Active Default):** Generates a structured Context Package (role, reporting chain, objective, approved scope/exclusions, acceptance criteria, prohibited decisions, escalation path) exportable as Markdown/JSON, accepts structured Specialist Submissions, and enforces independent review & revision cycles.
  2. **`deterministic_local` (Active Local Automation — Non-LLM):** Real Python rule-based analyzers inspecting live database records for bounded audits:
     - `Beast`: Requirements & intake gap analysis.
     - `Daredevil`: Independent QA traceability & verification coverage audit.
     - `Winter Soldier`: Secret-pattern & security baseline scan.
     - `War Machine`: Deterministic 6-blocker release readiness evaluation.
     - `Living Tribunal`: Independent governance & authority compliance audit.
  3. **`mock_demo` (Simulated Test Harness — Badged `MOCK`):** Deterministic simulator for demonstrating timeout, retry, escalation to Sirfaraz, and blocked task recovery without fabricating real AI execution.
  4. **`openai_compatible` (Optional External Adapter — Disabled by Default):** Clean HTTP adapter (`MYXMEN_LLM_ENABLED=false`) compatible with local Ollama or owner-configured OpenAI-compatible endpoints; never sends network requests or incurs cost unless explicitly enabled by Zak.

---

## ADR-005: Local Owner Authentication & Safe LAN Access

- **Status:** Accepted
- **Decision:**
  - **Loopback Mode (`127.0.0.1`, default):** Safe local owner mode. Zak and Sirfaraz operator personas can be switched seamlessly in the local session bar (with all mutations still strictly audited and authority-checked by active actor tier). Optionally protected by `MYXMEN_OWNER_PIN` if set.
  - **LAN Access Mode (`0.0.0.0`, opt-in for viewing Laptop-hosted MYXMEN from Pixel 7 Pro or vice versa):** Server **fails closed** on startup unless `MYXMEN_OWNER_PIN` (min 8 characters) is configured in the environment. Authenticated sessions use HMAC-SHA256 signed HttpOnly cookies (`SameSite=Lax`). Communication stays on trusted local Wi-Fi / hotspot or SSH tunnel (`ssh -L 8787:127.0.0.1:8787`) — documented explicitly in cross-device guides with UFW firewall rules.

---

## ADR-006: Cross-Device Packaging (Linux Mint + Pixel 7 Pro Termux / Debian PRoot)

- **Status:** Accepted
- **Decision:**
  - Provide self-contained repository scripts (`scripts/myxmen.sh`, `scripts/build.sh`, `scripts/check.sh`, `scripts/backup.sh`, `scripts/restore.sh`) using POSIX/bash compatibility without systemd or Docker requirements.
  - Strictly separate documentation commands by execution context:
    1. **Linux Mint (Dell Latitude 5420)** — native bash + preinstalled `python3`.
    2. **Android OS** — F-Droid Termux install, browser PWA install, Wi-Fi/hotspot settings.
    3. **Native Android Termux (Bionic ARM64)** — recommended phone runtime (`pkg install python git`), low RAM, zero PRoot overhead.
    4. **Debian PRoot inside Termux (Glibc ARM64)** — supported alternative when Zak prefers Debian container parity (`proot-distro login debian`, `apt install python3 git`), with clear warnings on ptrace I/O and memory discipline.
  - Include a clean `python3 -m myxmen doctor` diagnostic command verifying Python version, SQLite WAL support, writable data directory, schema migration state, port binding safety, and static bundle integrity.
