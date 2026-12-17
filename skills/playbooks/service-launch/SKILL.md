---
name: service-launch
description: Take a service from ready to live - go/no-go, staged rollout, canary criteria, hypercare, abort conditions, and post-launch review.
license: MIT
metadata:
  halx:
    category: playbooks
    version: 0.1.0
    maturity: reviewed
    tags: [playbook, launch, rollout, canary, hypercare, rollout-plan, go-live]
    last_reviewed: "2026-12-16"
    references:
      - https://sre.google/sre-book/reliable-product-launches/
      - https://launchdarkly.com/blog/what-is-a-canary-release/
---

# Service Launch Playbook

## Purpose

Execute a launch deliberately: confirm readiness, roll out gradually with written abort criteria, support users during hypercare, and exit with evidence - rather than flipping a switch and hoping.

## When to Use

Use for:

- A new service or major capability going live.
- Public beta or general availability.
- A new region, tenant class, or major dependency cutover.
- A re-launch after a significant redesign.

When not to use:

- Routine incremental changes (use `deployment-and-rollback`).
- Internal tools with no availability or data stakes - use a lightweight version of this plan.
- During another SEV1/SEV2 - postpone unless the launch is the fix.

## Roles

| Role | Responsibility |
| --- | --- |
| Launch owner | Runs the plan, calls go/no-go, owns the outcome |
| Service owner | Knows the system, fixes issues |
| On-call lead | Confirms paging, coverage, runbooks |
| SRE | Capacity, SLOs, rollout metrics |
| Security | Final security sign-off |
| Product | Success criteria, user comms, support readiness |
| Communications | Status page, customers, internal updates |

## Required Information

```text
- Production readiness review decision and open conditions
- Launch plan: stages, percentages, watch windows, abort criteria
- Kill switch / feature flag and who can pull it
- Rollback procedure (tested) and its time
- Canary metrics and thresholds (error rate, latency, saturation, business metrics)
- Capacity headroom for the expected launch traffic
- Customer communication plan and support readiness
- Data migration state (if any) and its compatibility window
- On-call schedule for the launch window and hypercare
```

## Procedure

### 1. T-14 days: plan

- Write the launch plan (one page): stages, timings, owners, abort criteria, rollback.
- Confirm all readiness conditions are closed or explicitly deferred with risk acceptance.
- Load test at expected launch traffic plus headroom.
- Support and docs ready; error messages user-friendly.
- Choose the launch window: when the people who can fix it are available. Avoid Fridays, holidays, and competing major events unless justified.

### 2. T-7 days: final checks

- [ ] Canary dashboard with thresholds exists
- [ ] Kill switch tested (actually turn it off in staging)
- [ ] Rollback tested end-to-end and timed
- [ ] Database migration compatible with rollback (expand/contract)
- [ ] On-call briefed; runbook links in the launch doc
- [ ] Customer comms drafted and approved
- [ ] Support trained on the top 10 expected questions

### 3. T-1: freeze and brief

- Change freeze on affected systems (except fixes).
- Final go/no-go meeting: readiness, capacity, security, on-call, comms.
- Record decision: GO / GO WITH CONDITIONS / NO-GO with reasons.

### 4. T-0: staged rollout

```text
Stage 0  internal only            watch 30-60 min
Stage 1  beta / 1% of traffic     watch 1-2 h
Stage 2  10%                     watch 2-4 h
Stage 3  50%                     watch 2-4 h (or overnight for global services)
Stage 4  100%                    hypercare begins
```

Rules:

- Define **abort criteria before** starting: e.g. "error rate > 2x baseline for 10 min", "p95 > 1.5x", "any data-integrity error", "support tickets > X".
- Evaluate at each gate with real data; do not advance because "it looks fine".
- One change at a time: do not also deploy unrelated fixes during rollout.
- Keep the previous version warm for rollback.

### 5. Abort or proceed

| Signal | Action |
| --- | --- |
| Error rate up, latency up, saturation | Stop rollout, investigate, roll back if not quick |
| Data integrity error | Abort immediately, incident, reconcile |
| Security signal | Abort, security incident process |
| Support ticket spike | Pause, triage |
| Cosmetic issues | Proceed, ticket them |
| Business metric collapse | Abort or flag off |

Rollback is a success action, not a failure. Decide with data.

### 6. Hypercare (1-2 weeks)

- Daily review of SLOs, errors, tickets, cost.
- Named engineer rota with context.
- Rapid fix path for launch bugs.
- Track issues in one list with severity.
- Exit criteria: error budget stable, ticket rate normal, no P1/P2 open, runbooks updated.

### 7. Post-launch review

- Did the launch plan work? What was missed in the readiness review?
- Actual vs. expected traffic, cost, latency.
- Update dashboards, alerts, runbooks, and the readiness checklist.
- Celebrate and document honestly.

## Decision Points

| Decision | Rule |
| --- | --- |
| Go/no-go? | All blocking conditions closed; if not, delay - it is cheaper than a failed launch. |
| Rollout percentage? | Start smaller when uncertainty is higher (new infra, new data paths). |
| Roll back or fix forward? | Roll back if the cause is the release and rollback is fast; fix forward only if rollback is riskier (irreversible migration) and documented. |
| Declare an incident? | Yes if user impact continues past the abort decision. |
| Launch at 100%? | Only after each stage's watch window with stable metrics. |
| Kill switch vs deploy rollback? | Flag for fast mitigation; deploy rollback for code-level issues. |

## Safety Considerations

- Rollback must be possible and tested at every stage; if it is not, you are not ready to launch.
- Do not launch during an active incident or a freeze.
- Do not combine launch with unrelated migrations or upgrades.
- Watch data integrity, not only error rates.
- Keep customer communication honest and timely.
- Do not let launch excitement override abort criteria.

## Escalation

Escalate to the launch owner for stage decisions, to the IC for incidents, to the security lead for security signals, and to the executive sponsor for a no-go vs. delay decision with business impact.

## Deliverables

- Launch plan with stages, owners, abort criteria.
- Go/no-go record.
- Rollout log with stage decisions and metrics.
- Hypercare issue list.
- Post-launch review.
- Updated readiness checklist.

## Completion Criteria

- [ ] Readiness conditions closed or accepted.
- [ ] Canary dashboard and thresholds in place.
- [ ] Kill switch and rollback tested.
- [ ] Staged rollout completed with recorded decisions.
- [ ] No open P1/P2 issues from the launch.
- [ ] Hypercare exit criteria met.
- [ ] Communications completed.
- [ ] Post-launch review written with follow-ups.

## Failure Modes and Anti-Patterns

- **Big-bang launch** with no stages.
- **Abort criteria invented after the bad signal** ("it's probably fine").
- **Launch at the end of the week** with no one available to fix it.
- **Rollback impossible** because the migration is one-way and nobody noticed.
- **Launching alongside other changes**, making attribution impossible.
- **Declaring success from a dashboard** while support drowns.
- **Skipping hypercare** and losing context.
- **Kill switch never tested** and broken when needed.
- **Readiness review conditions quietly ignored.**

## Security Considerations

- Final security sign-off before launch: authz matrix, secrets, dependency scan, threat model risks addressed.
- Launch communications should not disclose unpatched weaknesses or internal topology.
- Kill switches and feature flags are privileged controls - restrict who can toggle them and audit changes.
- Hypercare debugging must not weaken controls (debug endpoints, permissive CORS, verbose errors) without time-bound reversion.
- Customer data in launch experiments must follow privacy policy and tenant isolation.

## Follow-Up Actions

- Close hypercare issues or transfer them to the backlog with owners.
- Update the production-readiness checklist with lessons learned.
- Schedule a 30-day reliability review.

## Verification

- Every readiness condition is closed or has a recorded risk acceptance.
- The rollout log shows each stage with its metrics and the decision taken.
- Abort criteria were written before the launch, not after a bad signal.
- Kill switch and rollback were demonstrated, not assumed.
- Hypercare exit criteria are met before the launch is declared complete.
- The post-launch review is scheduled and the checklist updated.
