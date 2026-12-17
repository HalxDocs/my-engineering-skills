---
name: technical-debt-review
description: Make technical debt visible and decide deliberately - inventory, impact scoring, pay/contain/accept, roadmap integration, and outcome tracking.
license: MIT
metadata:
  halx:
    category: playbooks
    version: 0.1.0
    maturity: reviewed
    tags: [playbook, technical-debt, refactoring, prioritization, engineering-management, roadmap]
    last_reviewed: "2026-12-16"
    references:
      - https://martinfowler.com/bliki/TechnicalDebtQuadrant.html
      - https://sre.google/sre-book/postmortem-culture/
---

# Technical Debt Review Playbook

## Purpose

Turn vague "we have tech debt" into a ranked, owned list with explicit decisions (pay now, contain, accept) integrated into planning - and measure whether paying it down actually improved anything.

## When to Use

Use when:

- Quarterly planning, or before a major feature that touches a known-weak area.
- Velocity or reliability is degrading and the cause looks structural.
- After an incident that a known weakness contributed to.
- Onboarding feedback says the codebase is hard to change.
- A dependency or platform is aging out of support.

When not to use:

- To justify a rewrite ("it's all legacy") - that is an architecture decision with its own process.
- A single known refactor - just do it with the `refactoring` skill.
- As a venue for blame or for listing every TODO.

## Roles

| Role | Responsibility |
| --- | --- |
| Tech lead | Owns the register and prioritization proposal |
| Engineers | Supply evidence (pain, cost, risk) |
| Engineering manager | Capacity allocation, roadmap negotiation |
| Product partner | Agrees on trade-offs against feature work |
| Security/SRE | Risk input for security and reliability debt |

## Required Information

```text
- Sources: incident history, postmortem actions, review comments, on-call pain,
  dependency advisories, coverage/flakiness data, architecture smells, stale work markers,
  onboarding survey, support/ops tickets
- Cost model: engineer-hours per change, incident impact, security exposure,
  hiring/onboarding drag, infra cost
- Effort estimates (T-shirt or rough days) and risk of the fix
- Current commitments: feature roadmap, reliability work, security SLA work
```

## Procedure

### 1. Collect candidates (no filtering yet)

```text
- Recurring incidents / near misses
- "Scary" areas: no tests, one person understands it, every change is slow
- Outdated dependencies / unsupported runtimes
- Flaky tests, slow CI
- Manual processes (deploy, toil)
- Architectural knots (cyclic deps, shared tables, tangled boundaries)
- Documentation gaps that slow onboarding
- Security findings / accepted risks
```

### 2. Classify

| Quadrant | Meaning | Typical action |
| --- | --- | --- |
| Deliberate, prudent | "We know, we chose speed; repay soon" | Schedule |
| Deliberate, reckless | Cut corners with no plan | Address + process fix |
| Inadvertent, prudent | Learned a better design | Opportunistic refactor |
| Inadvertent, reckless | Nobody noticed the rot | Highest risk - inspect |

Type: code, architecture, test, dependency, infrastructure, documentation, process.

### 3. Assess impact with evidence

Score simply (1-3 each) and justify:

```text
Change cost      how slow is it to change safely?
Reliability      incident contribution, on-call pain
Security         exposure, unpatched risk
Developer drag   onboarding, confusion, context switching
Financial        infra cost, support cost
```

Avoid false precision: a one-line justification per score is the value, not the number.

### 4. Prioritize

- High impact + low effort: do now (sprint-sized).
- High impact + high effort: plan as an initiative with milestones (strangler, not big bang).
- Low impact: accept or delete from the register (an unmanaged list is itself debt).
- Security and data-loss items: follow their SLAs, not the debt process.

Balance capacity: e.g. 10-20% per sprint for debt plus dedicated reliability work from error-budget exhaustion. Negotiate with product explicitly.

### 5. Define done and how you will measure

```text
Debt item: "checkout service has no integration tests; p99 debug time 2 days"
Done:     integration suite covers the 5 critical paths in CI under 5 min
Measure:  change failure rate on checkout, time to diagnose, flaky rate
```

"Refactor the billing module" is not an item. "Extract pricing rules so they can be tested without the HTTP server, with characterization tests before and after" is.

### 6. Execute with safety

- Characterization tests first (see `refactoring`).
- Small steps, green at every step, separate from feature changes.
- Timebox with a checkpoint: if not finished, leave the tree working and re-plan.
- Delete the item from the register only when the measure moved - not when the code was "cleaned".

### 7. Review

Quarterly: what was paid, what moved, what was accepted, what was added. Update the register. If the same item keeps being deferred, either schedule it or accept it explicitly and stop listing it.

## Decision Points

| Decision | Rule |
| --- | --- |
| Pay now vs later? | Now if it blocks current work, causes incidents, or is security-relevant; else schedule or accept. |
| Refactor vs rewrite? | Refactor by default; rewrite only with a migration plan and evidence the old design cannot evolve. |
| Contain vs fix? | Contain (guardrails, monitoring) when fixing is expensive and risk is managed - record it. |
| Accept? | Explicit, with an owner and review date, not silent omission. |
| Capacity? | Negotiate with product using impact evidence, not "engineers want it". |
| Delete from register? | If no action will be taken and risk is acceptable - keep the list honest. |

## Safety Considerations

- Do not mix debt work with feature work in the same change without saying so.
- Do not start a multi-month rewrite from a debt review without architecture review.
- Keep tests green; a half-finished refactor is worse than the debt.
- Debt work that touches production needs the same deploy and rollback discipline.
- Protect against "debt work" that is really resume-driven rewrites - tie every item to a measured cost or risk.

## Escalation

Escalate to the engineering manager/product when capacity is the blocker, to the director when the debt is organisation-wide (platform, security, data), and to the security lead for security debt.

## Deliverables

- Debt register: item, type, impact, effort, decision, owner, due/review date, measure.
- Ranked plan integrated into the roadmap.
- Executed items with evidence of the measure moving.
- Accepted risks with owners and expiry.
- Quarterly review notes.

## Completion Criteria

- [ ] Candidates collected from multiple sources.
- [ ] Each item classified and scored with justification.
- [ ] Decision recorded: pay / contain / accept (with owner and date).
- [ ] Roadmap includes the agreed items and capacity.
- [ ] "Done" defined with a metric.
- [ ] Execution is incremental with tests.
- [ ] Outcomes measured; register reviewed quarterly.
- [ ] Security/data-loss items routed to their SLA process.

## Failure Modes and Anti-Patterns

- **The endless list**: everything is debt, nothing is prioritized.
- **Debt without evidence**: opinions instead of cost or risk.
- **"Debt sprint"** once a year, forgotten afterwards.
- **Rewrite disguised as debt repayment.**
- **Silent acceptance**: deferred forever without a decision.
- **Mixing refactors into feature PRs** with no review focus.
- **Measuring activity** (lines changed) instead of outcomes (change cost, incidents).
- **Letting the register grow stale** - it becomes fiction.
- **Ignoring product trade-offs** and burning goodwill.

## Security Considerations

- Security debt (unpatched deps, missing authz tests, weak secrets, legacy TLS) follows the vulnerability SLA, not quarterly planning.
- Debt registers describe weaknesses - restrict access to the team, and never include credentials or exploit details in shared documents.
- Accepted security risks need a named owner, compensating controls, and an expiry date.
- Refactors can accidentally remove security checks - characterization tests must include security negative tests.

## Verification

- Every register item has a decision (pay/contain/accept), an owner, and a review date.
- Each item scheduled for work has a measurable "done" definition.
- Executed items show before/after evidence for their measure.
- Accepted risks have a named owner, compensating controls, and an expiry.
- The roadmap and capacity allocation reflect the agreed items.
- The quarterly review is recorded and the register pruned.
