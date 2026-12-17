---
name: engineering-strategy
description: Turn business goals into technical direction - diagnosis, ranked priorities, bets with kill criteria, sequencing, and quarterly review.
license: MIT
metadata:
  halx:
    category: engineering-leadership
    version: 0.1.0
    maturity: reviewed
    tags: [leadership, strategy, roadmap, planning, prioritization, platform, build-vs-buy, metrics]
    last_reviewed: "2026-12-17"
    references:
      - https://www.oreilly.com/library/view/technology-strategy-patterns/9781492055488/
      - https://staffeng.com/guides/technical-direction
      - https://martinfowler.com/articles/patterns-of-scaling/
---

# Engineering Strategy

## Mission and Scope

Decide where engineering effort goes and why: diagnose the current constraint, choose a small number of priorities, state the bet behind each, sequence the work, and review it with evidence. A strategy is a set of choices about what *not* to do.

Covers technical direction at team/org level. It is not HR or budgeting policy, though it must respect both.

## When to Use

Use when:

- Annual/quarterly planning for a team or engineering org.
- Platform vs. product investment decisions.
- Build vs. buy, rewrite vs. evolve, centralize vs. federate.
- The team is busy but not making progress, or priorities conflict.
- Communicating technical direction to executives.

When not to use:

- A single project's design (use `system-design`/`architecture-review`).
- An incident (respond first).
- You have no mandate to change priorities - focus on influencing the decision owner.

## Required Inputs

- Business goals and constraints (revenue, customers, compliance, deadlines).
- Current state: architecture, reliability, security, delivery metrics, technical debt, team composition.
- Capacity: people, skills, on-call load, hiring plan.
- Competitive/market context and vendor options.
- Existing strategy and its results (what did last year's plan actually achieve?).

## Workflow

### 1. Diagnose before prescribing

```markdown
Where are we? (evidence: SLOs, DORA metrics, incident load, security findings, cost, customer pain)
What is the constraint? (speed, reliability, security, cost, skills, clarity, capacity)
What is noise? (things that feel urgent but do not move the goal)
```

Use the engineering maturity assessment and recent postmortems as input, not sentiment.

### 2. Define one goal and three priorities

```markdown
## Goal (12 months)
Make checkout reliable enough that enterprise customers can adopt it without custom SLAs.

## Priorities (ranked)
1. Eliminate checkout SEV1/2 incidents (error budget policy enforced).
2. Cut p95 checkout latency to 300 ms at 5x current traffic.
3. Make deploys boring: daily, reversible, canaried.

## Non-goals
- No new payment providers this year.
- No checkout rewrite.
```

Three priorities beat ten. Ranked means #3 can slip before #1.

### 3. State the bets and their kill criteria

```markdown
## Bet: the checkout latency is dominated by N+1 inventory calls, not the database.
Evidence: traces show 70% of time in 400 sequential inventory calls.
Kill criterion: if a prototype with batched calls does not cut p95 by 50% in 4 weeks, abandon and re-diagnose.
```

A bet without a kill criterion is a wish.

### 4. Sequence with dependencies and capacity

- Identify dependencies (platform work enabling product work), risky unknowns (spike first), and irreversible steps (last, with review).
- Capacity math: 4 engineers x 80% project time x 12 weeks = ~38 engineer-weeks; a plan needing 60 is fiction.
- Reserve 10-20% for toil, incidents, and debt (or error budget work).
- Now/next/later with outcomes, not feature names.

### 5. Communicate the narrative

One page for executives (problem, bet, outcome, cost, risk), one for engineers (why, what changes day to day, what is explicitly not happening). Written first, discussed second. Repeat it - strategy decays without repetition.

### 6. Govern quarterly

```markdown
Review: goal status, priority progress (metrics), bets kept/killed, capacity vs. plan,
        surprises, and what changed in the business.
Output: adjust priorities, reallocate capacity, record decisions in ADR/decision log.
```

Do not silently re-scope: changes are recorded and communicated.

### 7. Say no with alternatives

```text
"No to the new dashboard this quarter: it competes with priority 1 (incident load).
Here is what it would cost and what I would need to drop. Decision needed by ..."
```

## Decision Guide

| Decision | Questions that decide it |
| --- | --- |
| Platform vs. product investment | Is platform work the constraint for multiple teams? Measure duplicated effort and delivery delay. |
| Build vs. buy | Is it differentiating or commodity? Lifecycle cost, security, exit plan (`third-party-integration-review`). |
| Centralize vs. federate | Do teams share needs and trust? Central platform with golden paths, with federation for edge cases. |
| Rewrite vs. evolve | Can the current design meet the quality attributes with incremental work? Rewrite only with a migration plan and evidence. |
| Hire vs. automate | Repeated toil vs. one-time project; measure hours saved. |
| Fix reliability vs. ship features | Error budget and customer impact, agreed with product. |

## Verification

- The team can state the top three priorities without the leader present.
- The roadmap items map to the goal with metrics.
- Capacity math accounts for the plan (or the gap is explicit).
- Non-goals are known and respected.
- Bets have evidence and kill criteria; quarterly review actually killed or kept them.
- Executives can explain the strategy back correctly.
- Last quarter's claimed outcomes are checked against reality.

## Common Mistakes

- Strategy as a feature list ("we will build A, B, C").
- No non-goals.
- Ten priorities.
- Ignoring capacity and on-call load.
- Copying another company's architecture without their constraints.
- No feedback loop - plan never revised.
- Bets without evidence or kill criteria.
- Metrics that reward activity.
- Not communicating, or communicating once.
- Making the plan for the org chart rather than the problem.
- Promising dates without a real estimate and risk discussion.

## Security Considerations

Strategy sets risk appetite: security, privacy, and compliance are not "later" line items. Include them in priorities with owners and SLAs. Decisions about what data to collect, where it lives, and which vendors get it are strategic - involve counsel and security early. Protect strategy documents (they describe weaknesses, plans, and personnel); share the appropriate version with each audience.

## Deliverables

- Diagnosis with evidence.
- One goal, three ranked priorities, non-goals.
- Bets with evidence and kill criteria.
- Now/next/later roadmap with outcomes and capacity math.
- Executive one-pager and engineering narrative.
- Quarterly review cadence with metrics.

## Completion Criteria

- [ ] Current state diagnosed with evidence.
- [ ] Constraint identified, not just symptoms.
- [ ] Goal and ranked priorities (max 3) with non-goals.
- [ ] Bets justified with kill criteria.
- [ ] Sequenced roadmap within capacity.
- [ ] Communicated to both audiences, repeatably.
- [ ] Metrics defined per priority.
- [ ] Quarterly review scheduled and last quarter's outcomes checked.
- [ ] Risk appetite (security/privacy) included.
