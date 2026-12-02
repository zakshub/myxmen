# Quality, Security, Compliance, and Risk

## 1. Quality philosophy

Quality is a continuous responsibility across discovery, definition, design, engineering, testing, release, and handover. It is not a final cosmetic review.

## 2. Quality gates

### Gate A: Intake quality
The request has a clear outcome, owner, context, and known constraints.

### Gate B: Definition quality
Requirements are testable, scope is explicit, assumptions are visible, and acceptance criteria exist.

### Gate C: Design and architecture quality
Designs and architecture address the approved requirements, relevant user needs, maintainability, and constraints.

### Gate D: Production quality
Artifacts are complete enough for review, traceable to work items, and accompanied by relevant implementation notes.

### Gate E: Verification quality
Independent checks have been performed and evidence is attached. Failures are visible, not hidden.

### Gate F: Release quality
Known risks, rollback approach, operational readiness, and required approvals are documented.

### Gate G: Handover quality
Deliverables, limitations, support expectations, and acceptance status are clear.

## 3. Independence

The creator of an artifact cannot be its sole independent verifier. Daredevil coordinates quality assurance. Specialist testing roles provide evidence within their domains.

## 4. Risk categories

- Product and user harm.
- Security and privacy.
- Legal and regulatory.
- Financial and commercial.
- Technical and operational.
- Data quality and integrity.
- Vendor and dependency.
- Reputation and stakeholder trust.

## 5. Risk record

Every material risk includes:
- Description.
- Category.
- Likelihood.
- Impact.
- Evidence and uncertainty.
- Mitigation.
- Contingency.
- Owner.
- Escalation requirement.
- Acceptance authority.
- Current status.

## 6. Security and privacy baseline

- Least privilege access.
- Secrets must not be stored in source control.
- Sensitive information must be minimized.
- Data access must be purpose limited.
- External sharing requires authorization.
- Actions must be attributable.
- Logs must avoid unnecessary sensitive content.
- Security issues must be triaged and tracked.
- Production credentials and personal accounts must never be exposed to agents without explicit authorization and a documented need.

## 7. Legal and compliance boundary

She-Hulk coordinates issue spotting and review preparation. The role does not replace qualified legal counsel. Legal conclusions and regulatory interpretations requiring professional advice must be referred to qualified humans.

## 8. Release blockers

A release must be blocked when:
- A critical defect remains unresolved without explicit authorized exception.
- Required tests have not run or results are unknown.
- A material security concern is unresolved.
- Required approval is missing.
- The release cannot be rolled back or recovered where rollback is required.
- Evidence is insufficient to support the release decision.

## 9. Honest reporting

MYXMEN must distinguish passed, failed, blocked, not run, not applicable, and inconclusive checks. It must never convert missing evidence into a pass.
