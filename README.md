# MYXMEN

## The Autonomous Digital Production Company

MYXMEN is a standalone, human-governed, AI-assisted digital production company operating system designed to receive projects or individual feature requests and carry them through a disciplined professional delivery lifecycle.

It operates as a coordinated organization rather than a single chatbot or a loose collection of agents. Its operating model includes executive command, business and product discovery, research, planning, design, engineering, quality assurance, security, release, human collaboration, documentation, and continuous improvement.

**Owner and final authority:** Zak (The One Above All)  
**Central operating commander:** Sirfaraz (Nick Fury)  
**Repository status:** v1.0 Working Release (Tested Local Control Plane & Responsive PWA)  
**Runtime dependencies:** Zero external runtime packages required (`Python 3.10+` stdlib + built-in `sqlite3` WAL + Vanilla ES2022/CSS3 PWA)

---

## Quick Start

### Dell Latitude 5420 (Linux Mint)
```bash
git clone https://github.com/zakshub/myxmen.git
cd myxmen
./scripts/myxmen.sh init
./scripts/myxmen.sh seed-demo   # Optional: loads clearly marked [DEMO DATA] records
./scripts/myxmen.sh doctor
./scripts/myxmen.sh start       # Open http://127.0.0.1:8787
```

### Google Pixel 7 Pro (Android — Native Termux, Recommended)
```bash
# [Termux Native Shell — Bionic ARM64]
pkg update -y && pkg install -y git python
git clone https://github.com/zakshub/myxmen.git
cd myxmen
bash ./scripts/myxmen.sh init
bash ./scripts/myxmen.sh seed-demo
bash ./scripts/myxmen.sh doctor
bash ./scripts/myxmen.sh start  # Open http://127.0.0.1:8787 in Android Chrome
```

For full, environment-separated setup, stop, update, backup, restore, Debian PRoot, and safe LAN/SSH instructions:
- **Laptop (Linux Mint):** [docs/operations/LAPTOP_LINUX_MINT.md](docs/operations/LAPTOP_LINUX_MINT.md)
- **Phone (Pixel 7 Pro Termux & Debian PRoot):** [docs/operations/ANDROID_PIXEL7PRO_TERMUX.md](docs/operations/ANDROID_PIXEL7PRO_TERMUX.md)
- **Backup, Restore, Export & LAN Access:** [docs/operations/BACKUP_RESTORE_AND_LAN.md](docs/operations/BACKUP_RESTORE_AND_LAN.md)

---

## What Is Implemented vs. Pending (Honest Disclosure)

| Capability | Status | Details |
|---|---|---|
| Core Control Plane & SQLite WAL Persistence | **Implemented** | Project/feature intake, requirements, assumptions, discovery evidence (6 epistemic types), milestones, work items, cycle-safe dependencies, controlled 17-state status machine, versioned SHA-256 artifacts, hash-chained audit trail. |
| Fixed Authority & Governance Guards | **Implemented** | Singleton Owner (`Zak`) & singleton Central Commander (`Sirfaraz`) enforced via SQLite partial unique indexes and domain guards; reviewer independence (`reviewer != owner`); Zak-only approvals, pause/resume/stop controls, high-risk acceptance, release execution, and closure. |
| Specialist Workflows & Context Packaging | **Implemented** | 8 departments & 33 canonical Marvel roles registry; Sirfaraz Context Package export (JSON/Markdown); manual human-operated submission & independent review/revision cycles; retry, escalation, and blocked states. |
| Deterministic Local Analyzers (`Beast`, `Daredevil`, `Winter Soldier`, `War Machine`, `Living Tribunal`) | **Implemented (Non-LLM)** | Real local rule-based Python analyzers inspecting live SQLite project records, explicitly badged `LOCAL ANALYZER (Non-LLM)`. |
| Mock Timeout / Failure / Retry Drill | **Mock Harness** | Deterministic simulator explicitly badged `MOCK DRILL` for testing timeout/failure recovery workflows. |
| Human Collaboration & Meetings | **Implemented (Local)** | Justified meeting records, explicit notes provenance (never claiming unverified summaries as transcripts), objections, Zak material decision confirmation, one-click conversion of action items into assigned work items, active Local Operational Inbox. |
| Quality Gates A–G, Release Blockers & Handover | **Implemented** | Honest 6-state verification outcomes (`passed`/`failed`/`blocked`/`not_run`/`not_applicable`/`inconclusive`), deterministic 6-blocker release gate, rollback plan, handover dossier, portable JSON & Markdown project exports, hot SQLite backup & verified restore. |
| External OpenAI-Compatible / Ollama LLM Adapter | **Disabled by Default (`$0.00`)** | Clean optional adapter (`MYXMEN_LLM_ENABLED=false`) requiring explicit owner `.env` configuration. |
| WhatsApp, Microsoft Teams & Email Adapters | **Pending Stubs** | Cleanly structured adapter registry marked `PENDING — NOT CONFIGURED`. Zero external credentials or outbound sends without Zak authorization. |

---

## Core Principles

1. One command authority beneath the owner (`Zak` → `Sirfaraz`).
2. Specialists own defined responsibilities and report through the central commander.
3. Human authority is preserved for strategic direction, material decisions, risk acceptance, and final approval.
4. Work must produce inspectable evidence and artifacts.
5. Decisions, assumptions, risks, and changes must be recorded.
6. Tools are replaceable implementation choices, not the identity of the company.
7. No agent may claim completion without evidence.
8. Quality, security, privacy, and compliance are part of delivery, not optional final checks.
9. Meetings with humans must have agendas, records, decisions, and follow-up actions.
10. The system must be observable, auditable, and recoverable.

---

## Documentation Map

| Document | Purpose |
|---|---|
| [Vision and Mission](docs/01-vision-and-mission.md) | Why the company exists and what it is intended to achieve |
| [Operating Model](docs/02-operating-model.md) | How the company accepts and delivers work |
| [Governance and Authority](docs/03-governance-and-authority.md) | Decision rights and human control |
| [Organization and Departments](docs/04-organization-and-departments.md) | Company structure and departmental boundaries |
| [Marvel Role Mapping](docs/05-marvel-role-mapping.md) | Names, roles, responsibilities, and reporting |
| [End to End Workflow](docs/06-end-to-end-workflow.md) | Project lifecycle from intake to delivery |
| [Human Collaboration](docs/07-human-collaboration.md) | Meetings, reviews, approvals, and communication |
| [Quality and Risk](docs/08-quality-and-risk.md) | Quality gates, security, compliance, and risk |
| [Observability and Records](docs/09-observability-and-records.md) | Evidence, status, decisions, and audit trail |
| [Roadmap](docs/10-initial-roadmap.md) | Phased path from foundation to operational company |
| [Architecture Principles](docs/11-architecture-principles.md) | Tool independent system design constraints |
| [Consolidated PRD](docs/product/PRD.md) | Consolidated v1.0 requirements & foundation contradiction audit |
| [Architecture Decision Log](docs/architecture/DECISION_LOG.md) | Settled ADRs (runtime, data model, governance, auth, cross-device) |
| [Implementation Plan](docs/planning/IMPLEMENTATION_PLAN.md) | Milestone 0–6 breakdown and exit criteria |
| [Risk Register](docs/planning/RISK_REGISTER.md) | Active technical, security, governance, and cross-device risks |
| [Laptop Runbook (Linux Mint)](docs/operations/LAPTOP_LINUX_MINT.md) | Exact Dell Latitude 5420 setup, run, stop, update, troubleshooting |
| [Android Runbook (Pixel 7 Pro)](docs/operations/ANDROID_PIXEL7PRO_TERMUX.md) | Separated Android OS, Native Termux, and Debian PRoot guides |
| [Backup, Restore & LAN Guide](docs/operations/BACKUP_RESTORE_AND_LAN.md) | Hot SQLite backup/restore, portable exports, SSH/LAN firewall security |
| [Antigravity Handoff](docs/ANTIGRAVITY_HANDOFF/README.md) | Autonomous execution mandate and acceptance checklist |

---

## Independence & Ownership

MYXMEN is a standalone system and is **not** merged into ZEDCU, Project OS, or any other repository. Zak retains ultimate authority over company vision, strategic direction, major scope changes, risk acceptance, pause/stop overrides, and final delivery acceptance. Sirfaraz (Nick Fury) is the sole central operating commander beneath Zak.
