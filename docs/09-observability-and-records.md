# Observability, Evidence, and Organizational Records

## 1. Objective

The company must be understandable while work is happening. A human should be able to inspect what is being done, why it is being done, who owns it, what is blocked, what decisions are pending, and what evidence supports completion.

## 2. Required record types

- Project record.
- Intake record.
- Stakeholder record.
- Requirement record.
- Work item and dependency record.
- Agent assignment record.
- Meeting record.
- Decision record.
- Assumption register.
- Risk register.
- Artifact and version record.
- Test and verification record.
- Approval record.
- Release record.
- Delivery and acceptance record.
- Incident and learning record.

## 3. Evidence model

Every consequential claim should link to evidence where practical. Evidence may include source documents, research references, design files, code changes, test output, review findings, meeting confirmations, or approval records.

Evidence metadata should include:
- Evidence identifier.
- Source or artifact location.
- Created or observed timestamp.
- Author or producing role.
- Related work item.
- Evidence type.
- Verification status.
- Version or hash where applicable.
- Sensitivity classification.

## 4. Decision log

Record:
- Decision identifier.
- Decision statement.
- Context and options.
- Recommendation.
- Decision owner.
- Approval status.
- Rationale.
- Date and time.
- Affected requirements and work items.
- Revisit trigger, if any.

## 5. Operational visibility

The eventual interface should expose:
- Company overview.
- Active projects.
- Department activity.
- Role assignments.
- Work item status.
- Blockers and dependencies.
- Meetings and upcoming decisions.
- Approvals waiting for humans.
- Risks and incidents.
- Recent artifacts.
- Verification and release status.
- Audit history.

## 6. Audit requirements

Consequential actions must be attributable to a human or agent identity. Records should be append oriented where practical. Corrections should preserve history rather than silently overwrite material decisions.

## 7. Metrics

Potential operational metrics:
- Lead time from intake to delivery.
- Time spent awaiting human decisions.
- Work item completion reliability.
- Rework rate.
- Defect escape rate.
- Requirement change frequency.
- Verification coverage.
- Blocker age.
- Delivery acceptance rate.
- Cost per completed outcome, once costs can be measured reliably.

Metrics must be interpreted with context. They should not reward agents for producing excessive activity or splitting work into meaningless tasks.
