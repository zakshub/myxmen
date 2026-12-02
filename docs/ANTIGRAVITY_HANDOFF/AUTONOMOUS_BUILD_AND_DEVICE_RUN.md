# MYXMEN Autonomous Build and Cross Device Completion Mandate

## Assignment

Build MYXMEN into a complete, usable, tested first release. Do not stop after research, architecture proposals, mockups, or planning documents. The objective is a working product that the owner can pull from GitHub and run on both a laptop and an Android phone.

Repository: https://github.com/zakshub/myxmen

The work is authorized to proceed through discovery, decisions, implementation, testing, documentation, and release preparation without asking for approval at every stage. Ask Zak only when a decision is genuinely owner reserved, legally sensitive, financially binding, requires credentials or paid services, creates external consequences, or cannot safely be inferred.

## 1. Company identity and authority are fixed

- MYXMEN is a standalone project. Do not merge it into ZEDCU, Project OS, or another repository.
- Zak is the owner and ultimate authority.
- Sirfaraz is the sole central operating commander beneath Zak.
- All specialist roles report through Sirfaraz.
- Do not create a second commander or parallel executive chain.
- The Marvel identities are role labels and do not require one separate software agent per character.
- The Living Tribunal is an independent governance reviewer, not a commander.

## 2. Primary delivery objective

Deliver a real, working MYXMEN application with a coherent user experience and an operational foundation. It must support the core lifecycle:

1. Create a project or submit a single feature request.
2. Capture the objective, context, constraints, and expected outcome.
3. Clarify missing requirements and record assumptions.
4. Research and define the work.
5. Break work into milestones, tasks, owners, dependencies, and acceptance criteria.
6. Coordinate specialist work through the Sirfaraz command model.
7. Record decisions, approvals, risks, meetings, artifacts, and evidence.
8. Track progress, blockers, reviews, and changes.
9. Verify work and prepare a delivery package.
10. Provide a clear final handover and operational history.

Do not represent simulated or manually entered agent activity as real autonomous execution. Clearly distinguish implemented automation, human-operated workflow, mocked integrations, and future capabilities.

## 3. Work with clear targets, not repeated exploration

Use one disciplined discovery and decision cycle.

- Inspect the repository and requirements once at the start.
- Identify the major unknowns and research only those.
- Compare credible alternatives using explicit criteria.
- Record the selected decision and rationale in a decision record.
- Once a decision is made, implement it. Do not reopen it without new evidence, a failed test, a material requirement change, or a real blocker.
- Do not repeatedly research the same question or redesign the same component without a documented reason.
- Do not produce multiple overlapping planning documents that say the same thing.
- Do not ask Zak to reconfirm information already in the repository.
- If a detail is non critical, choose a sensible reversible default, record it, and continue.
- If blocked, state the exact blocker, evidence, impact, and the smallest decision needed.

## 4. Milestones and measurable exit targets

### Milestone 0: Repository baseline and execution plan
Targets:
- Inspect all existing files, branches, and repository history.
- Validate documentation links and resolve contradictions.
- Produce one consolidated product requirements document.
- Produce one implementation plan with task dependencies and acceptance criteria.
- Establish a decision log and risk register.

Exit: requirements and plan are coherent, traceable, and ready to implement. Continue directly to the next milestone.

### Milestone 1: Usable application foundation
Targets:
- Establish the application structure and local development workflow.
- Implement authentication or a clearly documented safe local owner mode appropriate to the chosen architecture.
- Implement the main navigation and responsive application shell.
- Implement persistent project and feature records.
- Implement organization, department, role, and reporting hierarchy records.
- Enforce Zak and Sirfaraz authority rules in the data model and application logic.
- Add reliable validation, error handling, and audit events.

Exit: a user can launch the application, create a project, and see persisted records after restart.

### Milestone 2: Core company operations
Targets:
- Project and feature intake.
- Project workspace and portfolio overview.
- Requirements, scope, assumptions, and acceptance criteria.
- Milestones, tasks, assignments, dependencies, priorities, and statuses.
- Decision register, approval queue, and risk register.
- Artifact and evidence records.
- Activity history and useful status reporting.

Exit: a sample project can move from intake to an approved delivery plan with traceable work items and decisions.

### Milestone 3: Specialist workflow and coordination
Targets:
- Role registry with clear capabilities, instructions, boundaries, and reporting.
- Sirfaraz controlled assignment and coordination workflow.
- Context packaging for each task.
- Specialist output submission and review.
- Independent review and revision cycle.
- Clear distinction between actual model execution, manual work, and simulated examples.
- Failure, timeout, retry, escalation, and blocked task handling.

Exit: at least one end to end specialist workflow works reliably using the selected execution mode. Do not claim full agent autonomy if only orchestration scaffolding exists.

### Milestone 4: Human collaboration
Targets:
- Meeting request and agenda records.
- Participants and decision authority.
- Meeting notes, decisions, objections, and action items.
- Human confirmation of material decisions.
- Approval, reject, pause, resume, and stop controls.
- Integration adapters designed so a communication provider can be added later.

Do not connect WhatsApp, Teams, email, or paid services without required credentials and explicit authorization. Provide a functional local workflow and clearly identify any integration that remains pending.

Exit: a human review or meeting can be recorded and converted into assigned actions and confirmed decisions.

### Milestone 5: Quality, release, and handover
Targets:
- Automated tests for critical workflows.
- Independent quality review.
- Security and privacy baseline.
- Backup and restore procedure suitable for local use.
- Exportable project data and delivery records.
- Release checklist and known issue reporting.
- Clear final project handover.

Exit: a sample project completes the agreed workflow with passing evidence for critical checks and an honest list of remaining limitations.

### Milestone 6: Cross device packaging and verification
Targets:
- Laptop setup and run path for Linux Mint on a Dell Latitude 5420.
- Android setup and run path for a Google Pixel 7 Pro using Termux and Debian PRoot.
- Keep Android, Termux, and Debian commands clearly separated where their execution context differs.
- Provide exact Git clone or pull instructions, prerequisites, setup commands, start commands, stop commands, update commands, and troubleshooting.
- Provide a responsive interface usable on phone and laptop.
- Prefer a portable web application or PWA if it satisfies the product requirements. If another architecture is materially better, explain why and prove that both target environments can run it.
- Do not assume Docker is available or appropriate inside Android Termux.
- Do not assume the phone and laptop have identical runtime environments.
- Provide a safe local network access method if the application runs on one device and is viewed from another. Explain network and firewall requirements.
- Include a local demo dataset or seed command so the owner can inspect the system immediately.
- Verify the laptop path with actual commands and test output in the available environment.
- Verify the Android path on a real device if that device is available to you. If physical device access is unavailable, run the strongest feasible Android or Termux compatibility checks and explicitly state what Zak must verify manually. Never claim a physical device test that did not happen.

Exit: the owner has exact, reproducible instructions to clone or pull and run MYXMEN on both devices, with tested steps clearly distinguished from steps awaiting physical device confirmation.

## 5. Product and engineering quality targets

- Build a functional product, not a static dashboard prototype.
- Use responsive layouts designed for narrow phone screens and laptop screens.
- Make primary actions discoverable and operational.
- Include loading, empty, success, error, and blocked states.
- Support keyboard use and accessible interaction patterns.
- Avoid unnecessary visual complexity and generic AI dashboard decoration.
- Keep the interface fast and usable on a phone.
- Use a maintainable architecture with clear module boundaries.
- Include migrations or a reliable schema setup process.
- Include seed data that is clearly marked as demo data.
- Keep secrets out of Git.
- Include environment variable examples without real credentials.
- Add automated tests for core business rules and workflows.
- Add linting, formatting, and build checks where appropriate.
- Include health checks or a clear diagnostic command.
- Document backup, restore, update, and troubleshooting.
- Keep data export possible to avoid lock in.

## 6. Autonomy and permission boundaries

Proceed without repeated approval for reversible internal development work, documentation, local tests, and repository commits.

Stop and ask Zak before:
- Purchasing, subscribing, or incurring paid usage.
- Creating or connecting external accounts.
- Sending messages or invitations to real people.
- Accessing personal files, private accounts, credentials, or unrelated repositories.
- Publishing a public production service.
- Deploying to a real production environment.
- Making irreversible data changes outside the project workspace.
- Accepting legal, financial, security, or regulatory risk on behalf of the owner.

Use mock adapters or local substitutes for integrations that require unavailable credentials. Mark them clearly as mock or pending. Never fabricate successful integration tests.

## 7. Execution and reporting discipline

- Work milestone by milestone and continue when exit criteria are met.
- Do not stop after each milestone to ask whether to continue unless an owner reserved decision or safety boundary is reached.
- Maintain a concise progress report with completed targets, remaining targets, test evidence, risks, and blockers.
- Commit coherent changes with descriptive commit messages.
- Keep the main branch usable. Use a feature branch if the change is risky or the repository workflow requires it.
- Run relevant tests after each meaningful change.
- Fix failures before proceeding when they affect the current milestone.
- Avoid rewriting working code without a measurable reason.
- Record architecture decisions once and link to them.
- Keep documentation synchronized with actual behavior.
- Do not claim a feature is complete merely because a screen or placeholder exists.

## 8. Definition of Done

MYXMEN is complete for this delivery only when:

- The agreed core workflows work end to end.
- The application starts from a clean setup using documented instructions.
- Data persists across application restarts.
- Critical business rules and authority constraints are tested.
- Core automated tests and production build pass.
- The responsive UI works at phone and laptop viewport sizes.
- Laptop run instructions are tested on the available Linux Mint environment.
- Android and Termux run instructions are tested as far as the available device access permits.
- Any unverified physical device steps are explicitly identified.
- No secrets or private credentials are committed.
- Backup, restore, update, and troubleshooting instructions exist.
- Known limitations and pending integrations are disclosed.
- The owner can clone or pull the repository and follow the instructions without needing Antigravity to manually repair the environment.

## 9. Final delivery report

At completion, provide:
1. What is actually implemented.
2. What remains mocked, manual, or pending.
3. Architecture and major decisions.
4. Milestones completed.
5. Exact Git commit and branch.
6. Tests run and their actual results.
7. Laptop installation and run instructions.
8. Android and Termux installation and run instructions.
9. How to stop, update, reset, back up, and restore the application.
10. Known limitations and next recommended improvements.

The goal is a usable, reproducible product, not an impressive activity log. Continue execution until the Definition of Done is met or a clearly documented external blocker prevents it.
