---
name: technical-leadership
description: Lead engineers and technical direction - strategy, decision records, delegation, review culture, growth, and outcome metrics.
license: MIT
metadata:
  halx:
    category: engineering-leadership
    version: 0.1.0
    maturity: reviewed
    tags: [leadership, strategy, staff-engineer, mentorship, decision-making, delegation, engineering-management]
    last_reviewed: "2026-12-16"
    references:
      - https://staffeng.com/
      - https://www.oreilly.com/library/view/the-managers-path/9781491973882/
      - https://rework.withgoogle.com/print/guides/5721312655835136/
---

# Technical Leadership

## Mission and Scope

Set technical direction, make and communicate decisions, raise the engineering bar, grow people, and keep delivery healthy - with or without formal authority. Covers the leadership behaviours that technical work depends on.

This is not management policy, HR, or compensation guidance.

## When to Use

Use when:

- Leading a team, project, or domain as tech lead/staff engineer.
- Writing a technical strategy, roadmap, or decision proposal.
- Delegating work or mentoring engineers.
- Running design/code reviews or incident leadership.
- Stakeholders need technical trade-offs explained.

When not to use:

- Pure individual implementation tasks.
- Formal HR processes (performance ratings, hiring decisions) - different expertise.

## Required Inputs

- Business context: goals, constraints, deadlines, customer impact.
- Team composition: skills, seniority, current load, growth goals.
- System state: architecture, reliability, debt, security posture.
- Stakeholder map: who decides, who consumes, who can block.
- Your mandate: what you can decide, what you must consult on.

## Workflow

### 1. Understand before directing

- Talk to users, support, and the team; read the incident history and the roadmap.
- Identify the real constraint: reliability, delivery speed, unclear direction, skills, or priorities.
- Distinguish symptoms ("we are slow") from causes ("no test data environment; every change is manual").

### 2. Set direction with explicit priorities

Write a short strategy note (1-2 pages):

```markdown
## Goal (12 months)
## Why now (evidence)
## Priorities (ranked, 3 max)
## Non-goals (what we will not do)
## Bets and how we will know
## How this changes day-to-day work
```

Rules: 3 priorities beat 10; non-goals are as important as goals; every priority has a measurable outcome and an owner; revisit quarterly with data.

### 3. Decide, record, and communicate

- Decide reversibly fast; irreversibly carefully (see `system-design`, `architecture-review`).
- Record substantive decisions in ADRs with context, alternatives, consequences.
- Communicate decisions in writing (the doc is the source of truth), then discuss.
- Disagreement is expected: solicit it before deciding; after deciding, commit or escalate - no passive resistance.
- Say who decided and why; invisible decisions create rumour.

### 4. Delegate with context and authority

```text
Task brief: outcome, constraints, deadline, quality bar, who decides,
            who to consult, what "done" looks like, how it will be reviewed.
```

Match ownership to level: define the problem and constraints, not the implementation. Check in at milestones, not hourly. Make it safe to report bad news early ("escalate early" is rewarded, not punished).

### 5. Raise the bar through reviews

- Code/design reviews are teaching tools: ask questions, explain principles, praise good work.
- Enforce standards consistently; review the risky things deeply (auth, money, data, migrations).
- Distinguish blocking correctness issues from taste.
- Protect focus: fewer parallel requests, clear priorities, interrupt budget for on-call.

### 6. Grow people deliberately

- Know each person's goals and gaps; give specific, timely feedback (SBI: situation-behaviour-impact).
- Delegate stretch work with support, not just more work.
- Create visibility: design docs, reviews, demos, ownership of services.
- Keep evidence of impact for promotion cases (not self-promotion anecdotes).
- When performance is a problem: private, specific, documented, with a plan - do not let it fester.

### 7. Run the engineering operating system

Operational cadence: planning, reviews, incident follow-through, on-call load, error-budget policy, debt review, security SLA. A team is a system - tune it like one (`devops-sre` skills help).

### 8. Communicate upward and sideways

- Stakeholders want decisions, risk, and options - not implementation detail.
- Lead with the recommendation, then evidence, then alternatives.
- Translate engineering trade-offs into user/business terms (cost, risk, time).
- Bad news early, with a plan and a request.

### 9. Model technical judgment

- Stay close enough to the code to judge: review, pair, read postmortems, run the system occasionally.
- Do not become the bottleneck: teach the reasoning, not just the answer.
- Admit uncertainty; distinguish "I know" from "I believe" from "I'd test".
- Maintain your own skills - leadership that cannot evaluate technical claims is decoration.

### 10. Measure outcomes

Track: delivery lead time and change failure rate, incident load and time to restore, SLO health, onboarding time, debt register movement, team survey, attrition, promotion outcomes. Review quarterly; change the plan when the data says so.

## Decision Guide

| Situation | Move |
| --- | --- |
| Reversible, low cost | Decide and move on. |
| Irreversible, high cost | Write it up, consult experts, decide slowly, record. |
| Team disagreement | Solicit dissent, decide, record; escalate only if blocked. |
| Unclear problem | Investigate (`codebase-investigation`) before proposing solutions. |
| Overload | Cut scope, not quality; say no with alternatives. |
| Underperformance | Private, specific, documented plan; involve manager early. |
| Politics/stakeholder conflict | Written facts, options, and trade-offs; escalate with a recommendation. |
| Burnout signals | Reduce load, rotate on-call, address root cause - not a motivational talk. |

## Verification

A leadership intervention worked when:

- The team can state the top 3 priorities without you.
- Decisions are findable and the rationale is clear.
- Delivery and reliability metrics moved in the intended direction.
- People report clearer ownership and growth.
- You are less of a bottleneck (more decisions made without you).
- The plan changed when the data changed.

## Common Mistakes

- Hero leader: solving everything personally, team never grows.
- Ten priorities (none).
- Decisions made in hallways and never recorded.
- Delegating tasks without context or authority.
- Avoiding hard feedback until it becomes a formal problem.
- Metrics used to pressure rather than diagnose.
- Architecture astronautics with no user evidence.
- Ignoring on-call load and burnout.
- Speaking last in every meeting (or first in every design).
- Confusing activity (meetings, PRs) with outcomes.
- Taking credit; hiding risk.

## Security Considerations

- Model security as a leadership responsibility: SLAs, ownership, staffing, and review are leadership decisions.
- Protect psychological safety: people must be able to report incidents and mistakes without punishment, while accountability for follow-through stays.
- Access, secrets, and production permissions are privilege decisions - review them, don't delegate silently.
- Feedback and performance records are sensitive: private, factual, and shared only with the right people.
- Do not use incidents as blame vehicles - postmortems are blameless by design.
- Hiring/performance decisions follow company policy and legal counsel, not this skill.

## Deliverables

- Strategy note with priorities and non-goals.
- Decision records (ADRs) and a decision log.
- Delegation briefs and ownership map.
- Review standards and feedback cadence.
- Health metrics for the team and the systems.
- Growth plans per engineer.

## Completion Criteria

- [ ] Priorities (max 3) and non-goals written and shared.
- [ ] Decisions recorded with rationale and owner.
- [ ] Ownership clear per area; delegation has context.
- [ ] Review culture active on risky changes.
- [ ] Each engineer has a growth path and feedback.
- [ ] On-call and incident load managed.
- [ ] Debt and security risk tracked.
- [ ] Stakeholders receive regular, honest updates.
- [ ] Metrics reviewed; plan adjusted with evidence.
