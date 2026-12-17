---
name: architecture-review
description: Review a design or existing architecture - requirements fit, boundaries, failure modes, security, cost, and a recorded decision.
license: MIT
metadata:
  halx:
    category: playbooks
    version: 0.1.0
    maturity: reviewed
    tags: [playbook, architecture, design-review, adr, technical-decision, system-design]
    last_reviewed: "2026-12-16"
    references:
      - https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions
      - https://www.infoq.com/articles/architecture-reviews/
---

# Architecture Review Playbook

## Purpose

Decide, with evidence and explicit trade-offs, whether a proposed design (or a significant existing architecture) is fit for purpose - and record the decision with conditions so future engineers know why.

## When to Use

Trigger for:

- A new service, major subsystem, or cross-team integration.
- A change in data model, consistency model, public interface, or tenancy.
- Choosing among technologies with long-term consequences.
- An acquisition or vendor integration.
- A post-incident design change.
- Annual review of a critical system.

When not to use:

- Local refactors and implementation choices inside an established design (`clean-architecture` handles those).
- Emergency fixes - act first, review after.
- A design small enough that the ADR template alone suffices.

## Roles

| Role | Responsibility |
| --- | --- |
| Author/owner | Presents, provides evidence, owns conditions |
| Reviewers | Staff/principal engineers from adjacent domains |
| SRE reviewer | Operability, failure modes, capacity |
| Security reviewer | Trust boundaries, data, authn/authz |
| Data owner | Model, retention, migration |
| Product owner | Requirements and priorities |
| Decision owner | Records approve / approve-with-conditions / reject |

## Required Information

```text
- Design document (problem, requirements, capacity, interfaces, data, alternatives, failure modes)
- Context: scale, SLOs, traffic, tenants, regions, budget
- Constraints: existing stack, team size, deadline, compliance
- Evidence: benchmarks (with methodology), prototypes/spikes, prior art
- Migration and rollout plan
- Draft ADR
```

Circulated at least 48 hours before the review.

## Procedure

### 1. Pre-read (reviewers)

Read the design, note the three biggest risks you want answered. Arrive with questions, not a redesign.

### 2. Meeting (60-90 min)

```text
5 min   Context and problem
10 min  Requirements, non-goals, capacity math
15 min  Proposed design walk-through
20 min  Risk deep dive: failure modes, data, security, operations
10 min  Alternatives and decision
10 min  Open questions and decision
```

### 3. Review lenses (the questions that matter)

| Lens | Ask |
| --- | --- |
| Requirements fit | Does each quality attribute map to a mechanism? What is over-engineered? |
| Simplicity | Is the complexity earning its keep? Could a boring option work? |
| Boundaries | Clear modules/services? Data ownership? Shared tables? |
| Data | Model, consistency, retention, deletion, migration, tenant isolation |
| Failure | Dependency down, partition, overload, corruption, region loss - behaviour of each |
| Security | Trust boundaries, authz per object, secrets, abuse cases, supply chain |
| Operations | Who runs it, what pages, dashboards, runbooks, rollback, cost |
| Evolution | Reversibility, versioning, what would cause a rewrite |
| Team fit | Can this team build and operate it? Ownership? On-call? |
| Alternatives | At least two compared honestly |

### 4. Decision

```text
APPROVE                 design is sound; record ADR
APPROVE WITH CONDITIONS non-blocking gaps, owner + date each
SPIKE FIRST             unresolved technical question; time-boxed investigation
REJECT                  fundamental gap; state what would change the decision
```

Blocking examples: no failure-mode plan for critical paths, unbounded resource usage, no data ownership, open critical security concern, no owner/on-call, unproven assumption carrying the whole design.

### 5. Record

Write the ADR (context, decision, consequences, alternatives) and link the review notes. Conditions are tracked in the issue tracker.

## Decision Points

| Decision | Rule |
| --- | --- |
| Decide now or spike? | If the answer depends on an unmeasured assumption, spike (time-boxed with an exit criterion). |
| Approve with conditions? | Only when conditions cannot invalidate the design. |
| Reversibility | Irreversible or expensive decisions need deeper review than reversible ones. |
| Disagreement | Record dissent in the ADR; the decision owner decides and owns it. |
| Existing system review | Focus on risk and change cost, not a rewrite wishlist. |

## Safety Considerations

- Do not approve a design you do not understand; ask until it is clear.
- Separate objections of correctness/risk from taste ("I would have used X").
- Avoid fashion-driven architecture: demand evidence for the complexity.
- The author's deadline is not a technical argument; conditions can carry dates.
- Reviews are blameless; the goal is a better system, not a verdict on the author.

## Escalation

Escalate to the engineering director when the decision owner and reviewers disagree on a blocking risk, when the design affects multiple teams' SLOs, or when a reversal would be expensive.

## Deliverables

- Review notes with lenses covered and findings.
- ADR with decision, consequences, alternatives, dissent.
- Conditional items with owners and dates.
- Follow-up review date for conditions or the first production month.

## Completion Criteria

- [ ] Design doc and evidence circulated.
- [ ] Requirements and non-goals understood.
- [ ] All review lenses addressed (or explicitly N/A).
- [ ] Failure modes, security, and operability discussed.
- [ ] Alternatives compared and decision recorded.
- [ ] Conditions have owners and dates.
- [ ] ADR committed and linked.
- [ ] Decision communicated to stakeholders.

## Follow-Up Actions

- Verify conditions before launch (ties into production-readiness-review).
- Re-review after the first month in production or on material design change.
- Feed recurring review findings into the authoring guide and standards.

## Verification

- Every review lens was covered or explicitly marked not applicable.
- The decision and its rationale are recorded in an ADR and committed.
- Conditions have owners and dates and are tracked.
- Dissent is recorded, and the decision owner is named.
- The decision was communicated to the teams affected.
- A follow-up review is scheduled for conditions or the first month in production.

## Failure Modes and Anti-Patterns

- **Rubber-stamping** because the design is long or the author is senior.
- **Redesigning in the meeting** instead of asking questions and deciding.
- **No alternatives** - the first design becomes inevitable.
- **Architecture astronautics**: complexity without a requirement.
- **Review by hierarchy** rather than evidence.
- **Unresolved disagreement without a recorded decision.**
- **Conditions forgotten** after approval.
- **Reviewing without the people who will operate the system.**
- **Treating the ADR as documentation theatre** rather than a decision log.

## Security Considerations

- Design documents and review notes describe weaknesses: restrict access, and never include real credentials, customer data, or unpatched vulnerabilities in shared material.
- The security reviewer must be independent and able to block; a design touching auth, money, PII, or the public internet needs that review before approval.
- Accepted risks need a named owner and an expiry date, and must appear in the ADR.
