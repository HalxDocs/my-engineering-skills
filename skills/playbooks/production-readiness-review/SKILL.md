---
name: production-readiness-review
description: Gate a launch or major change with evidence - reliability, security, data, operations, cost - and a recorded go/no-go decision.
license: MIT
metadata:
  halx:
    category: playbooks
    version: 0.1.0
    maturity: reviewed
    tags: [playbook, production-readiness, launch, review, sre, security, operations]
    last_reviewed: "2026-12-16"
    references:
      - https://sre.google/sre-book/reliable-product-launches/
      - https://www.atlassian.com/incident-management
---

# Production Readiness Review Playbook

## Purpose

Decide, with evidence rather than optimism, whether a service or major change is ready for production and for the humans who will operate it - and record the decision, conditions, and accountable owner.

## When to Use

Use when:

- Launching a new service or a major feature with production impact.
- Introducing a new data class (PII, payment data), a new region, or a new external dependency.
- A significant architecture change, dependency upgrade, or migration.
- Coming out of a major incident that exposed readiness gaps.
- A high-traffic event (campaign, migration) needs a readiness check.

When not to use:

- Routine small changes covered by normal review, tests, and CI.
- A purely internal tool with no data or availability stakes - use the lightweight checklist at the end.
- During an incident - respond first.

## Scope Tiers

| Tier | Example | Review |
| --- | --- | --- |
| Full | New customer-facing service, payments, PII | Meeting + evidence pack + sign-off |
| Standard | Major feature on an existing service | Checklist + async review by owner + SRE |
| Lightweight | Internal tool, low stakes | Self-assessment checklist |

Choose by blast radius, not by how much work the review is.

## Roles

| Role | Responsibility |
| --- | --- |
| Service owner | Prepares the evidence, presents, owns conditions |
| SRE/reliability reviewer | Asserts SLOs, capacity, failure modes, operability |
| Security reviewer | Threat model, authn/authz, secrets, supply chain, data handling |
| Data owner | Classification, retention, backups, migration safety |
| On-call lead | Confirms ownership, paging, runbooks, training |
| Product owner | Confirms user impact and launch criteria |
| Decision owner | Makes the final call (engineering director or delegate) |

## Required Information (Evidence Pack)

```markdown
- Design doc / ADR and architecture diagram
- SLOs and the dashboard/alert rules that measure them
- Load test results and capacity plan (peak, headroom, scaling behaviour)
- Failure-mode analysis: dependency down, zone loss, overload
- Threat model and security review findings
- Data classification, retention/deletion, and privacy review
- Backup/restore evidence (last successful restore test, RPO/RTO)
- Migration plan (expand/contract), rollback, and dry-run results
- Deploy and rollback procedure, tested
- On-call ownership, escalation, runbooks (linked), training done
- Dependency inventory with owners and limits
- Cost estimate and budget owner
- Compliance/licensing review status
```

## Procedure

### 1. Schedule and scope

Owner requests the review at least a week before launch (tier-dependent), with the tier agreed by the SRE reviewer. Attendees confirmed, evidence pack circulated 48 h before the meeting.

### 2. Self-assessment

Owner completes the checklist honestly, marking each item Pass / Fail / N/A-with-reason. Failures are either fixed or proposed as accepted risks with a named acceptor.

### 3. Review meeting (60-90 min)

Walk through in this order (questions, not slides):

1. What does it do, for whom, and what breaks if it is down?
2. SLO and error budget; how alerts fire; what pages at 3 a.m.
3. Capacity: peak estimate, measured headroom, what happens at 2x.
4. Failure modes: dependency down, zone loss, bad deploy, data corruption - behaviour of each.
5. Security: threat model top risks, authz tests, secrets, dependency scan.
6. Data: classification, backups tested, retention/deletion, migration rollback.
7. Operations: deploy/rollback demonstrated, runbooks, on-call, escalation.
8. Cost and ownership.

Reviewers may ask for commands to be run live (restore a backup, roll back in staging, show the dashboard).

### 4. Decision

```text
READY                 all blocking items pass
READY WITH CONDITIONS non-blocking gaps with owner + date; launch may proceed
NOT READY             blocking gap(s); re-review after fixes
```

Blocking criteria (non-negotiable examples):

- No tested backup/restore for stateful data.
- No rollback path for the deploy (or untested).
- No owner and no on-call.
- Open critical/high security finding without accepted risk.
- No SLO/alerting for a customer-facing service.
- Migration that cannot be rolled back or run safely under load.
- Unbounded resource usage (no limits/timeouts/quotas).

Record the decision in the repository/issue with attendees, conditions, and dates.

### 5. Follow-up

Conditions tracked to closure; a launch review that never checks its conditions is ceremony. Re-review if the design changes materially.

## Checklist (condensed)

**Reliability:** SLO defined; replicas across zones; timeouts/retries/bulkheads; graceful degradation; capacity tested; quota/limits.
**Observability:** Golden signals; dashboards; symptom alerts with runbooks; traces; log redaction.
**Security:** Threat model; object-level authz tested; secrets managed; dependency scan; injection/upload/SSRF reviewed; rate limits.
**Data:** Classified; encrypted; backed up and restored; retention/deletion; migration reversible; integrity checks.
**Operations:** Deploy and rollback tested; GitOps record; on-call and escalation; runbooks; postmortem culture.
**Cost/ownership:** Budget; owner; deprecation path.
**Compliance:** License, privacy, audit logging, contractual constraints.

## Decision Points

| Decision | Rule |
| --- | --- |
| Block or condition? | Block on data loss, security, rollback, ownership; condition on polish, docs, minor capacity headroom with dates. |
| Who accepts risk? | The accountable engineering owner, in writing, with an expiry date - not the reviewer. |
| Launch with partial capacity? | Only with load-shedding and a documented scaling trigger. |
| Skip the review for urgency? | Record the risk in writing; do the review after launch within a stated window. |
| Re-review? | On material design change or missed conditions. |

## Safety Considerations

- Evidence over presentations: demand a live restore/rollback demo for critical claims.
- The reviewers must be independent of the launch pressure; do not let a deadline decide readiness.
- Do not accept "we will fix it after launch" for data-loss, security, or rollback items.
- Conditions with dates, not vague promises.
- Review the operational burden honestly - a service nobody can operate is not ready.

## Escalation

Escalate to the engineering director when owner and reviewers disagree on blocking status, when a risk is accepted against reviewer objection, or when conditions are overdue. Security findings escalate to the security lead. Data handling disagreements to counsel.

## Deliverables

- Completed checklist with evidence links.
- Review record: attendees, findings, decision, conditions, owners, dates.
- Updated runbooks/dashboards/alerts as a result.
- Launch and rollback plan.

## Completion Criteria

- [ ] Evidence pack complete and verified.
- [ ] Checklist items resolved or explicitly accepted with owner and expiry.
- [ ] Deploy and rollback demonstrated.
- [ ] Backup restore demonstrated for stateful data.
- [ ] SLO, alerts, dashboards, and runbooks in place.
- [ ] Security review closed or risks accepted.
- [ ] On-call owner and escalation confirmed.
- [ ] Decision recorded and communicated.
- [ ] Conditions tracked to closure.

## Follow-Up Actions

- Re-run the review after the first month of production (what did we miss?).
- Feed lessons into the checklist.
- Schedule the next review for major changes, not only launches.

## Verification

- Every checklist item has an evidence link or a recorded failure with an accepted risk.
- Claimed demos were executed live (rollback in staging, backup restore), not just described.
- Conditions have an owner and a date and are tracked in the issue tracker.
- The decision record is committed with attendees and dissent.
- A first-month post-launch review is scheduled.

## Failure Modes and Anti-Patterns

- **Rubber stamp under launch pressure** - the most common failure.
- **Slide-driven review** with no evidence or demos.
- **Conditions forgotten** after launch.
- **Reviewers with a conflict of interest** deciding alone.
- **Reviewing code but not operations** (who pages? can they roll back?).
- **Blocking on polish while missing a data-loss risk** (or the reverse).
- **No decision recorded** - "we discussed it" is not a gate.
- **Checklist copied and not adapted** to the service's actual risk.

## Security Considerations

- The evidence pack describes architecture and weaknesses: store it with restricted access, and never include real credentials or production data.
- Security findings must be tracked to closure; accepted risks need a named owner and an expiry date.
- Reviewers should verify authz tests and secret handling themselves, not trust a claim.
- Public launch communications should not reveal unpatched weaknesses.
