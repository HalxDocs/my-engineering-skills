---
name: slo-and-error-budgets
description: Define and use SLIs, SLOs, SLAs, and error budgets - user-centric targets, windows, burn rates, and release policy.
license: MIT
metadata:
  halx:
    category: devops-sre
    version: 0.1.0
    maturity: reviewed
    tags: [sre, slo, sli, sla, error-budget, reliability, burn-rate]
    last_reviewed: "2026-12-16"
    references:
      - https://sre.google/workbook/implementing-slos/
      - https://sre.google/sre-book/service-level-objectives/
      - https://sre.google/workbook/alerting-on-slos/
---

# SLOs and Error Budgets

## Mission and Scope

Define reliability targets from the user's perspective, measure them from real telemetry, and use the resulting error budget to make explicit decisions about releases, risk, and investment. An SLO is a decision-making tool, not a dashboard decoration.

## When to Use

Use when:

- Launching or adopting a service and needing a reliability target.
- Deciding whether to slow releases to fix reliability.
- An alert should be tied to user impact rather than a raw cause.
- Negotiating an SLA or reporting reliability to stakeholders.
- Reviewing whether a metric is meaningful.

When not to use:

- A one-off script or a prototype with no users.
- You do not yet have telemetry - build the SLI measurement first.
- The product is failing for reasons unrelated to reliability (that is a product problem).

## Required Inputs

- The user journeys that matter and what "good" means for each.
- Existing telemetry (request metrics, traces, logs) or the ability to add it.
- Stakeholders: who agrees to the SLO and who acts when the budget is spent.
- Contractual obligations (SLA) if any.

## Definitions

| Term | Meaning |
| --- | --- |
| SLI | A measured proportion of good outcomes: good events / valid events |
| SLO | A target for an SLI over a window: "99.9% over 28 days" |
| SLA | A contract with consequences (credits) - usually looser than the SLO |
| Error budget | `1 - SLO` (e.g. 0.1% of requests may fail in the window) |
| Burn rate | How fast the budget is being consumed, as a multiple of the sustainable rate (1x) |

An SLI is a ratio, not an average: `successful requests / total valid requests`, `requests faster than 300 ms / total requests`. Averaging latencies hides the users who suffer.

## Workflow

### 1. Pick user-centric SLIs

Start from what the user experiences:

```text
- Availability: request succeeds (non-5xx, correct response)
- Latency: request completes within a threshold (300 ms for reads)
- Correctness: response is accurate (payment applied, not just 200)
- Freshness: data is within N minutes
- Durability: acknowledged data is not lost
```

Measure as close to the user as you can (edge/load balancer/real client), not deep inside one service, and exclude client errors (4xx that are the caller's fault) from the denominator explicitly - or include them with a documented reason.

### 2. Write the SLO specification

```markdown
SLI: proportion of HTTP requests to the public API that return a non-5xx response
     within 500 ms, measured at the edge load balancer.
SLO: >= 99.9% over a rolling 28-day window.
Owner: checkout team.
```

One or two SLOs per user journey, not twenty. Latency + availability covers most.

### 3. Set the target honestly

- Start where you are, then ratchet: measure for 4 weeks, target slightly better than current, not 100%.
- 100% is the wrong target: it removes the budget and the ability to change anything.
- Tiers by service criticality: 99.9% user-facing, 99.5% internal, 99% batch.
- Tighter SLOs cost more (redundancy, slower deploys). The target is a product decision.
- An SLA should be looser than the SLO, or you have no margin.

### 4. Define the error budget policy *before* an incident

Write down what happens at various budget states:

```text
Budget > 50%:  normal release cadence.
Budget 10-50%: reliability review at the next planning; risky changes need extra canaries.
Budget < 10%:  feature freeze except reliability work and critical fixes; incident review required.
Budget exhausted: releases only for reliability/security; postmortem actions prioritized; escalate to leadership.
Exceptions require the engineering owner's written approval.
```

A policy nobody follows is worse than none: name the decision-maker.

### 5. Alert on burn rate, not raw thresholds

Multi-window, multi-burn-rate:

| Window | Burn rate | Budget consumed | Action |
| --- | --- | --- | --- |
| 1 h | 14.4x | 2% in 1 h | Page |
| 6 h | 6x | 5% in 6 h | Page |
| 3 d | 1x | 10% in 3 d | Ticket |
| 28 d | 1x | Budget tracking | Dashboard |

Short windows catch outages fast; longer windows catch slow burns without paging on transient blips. Require both a short and a long window to reduce false pages (e.g. 1 h AND 5 min).

### 6. Wire the measurement

- Edge metrics or logs -> Prometheus/Metric backend -> recording rules for good/total events per window -> burn-rate rules.
- Validate with a synthetic failure: inject errors and confirm the alert fires within the expected time.
- Keep a dashboard: current SLI, budget remaining, burn rates, top error contributors.

### 7. Review monthly

- Budget consumption trend and causes.
- Are alerts firing usefully (pages per week, false positives)?
- Is the SLO still reflecting user pain? Adjust with evidence.

## Decision Guide

| Question | Rule |
| --- | --- |
| Which SLI first? | Availability of the most critical user journey, then latency. |
| Event-based or window-based? | Event-based (request ratio) when you have per-request data; window-based (good minutes/total) for continuous services. |
| What target? | Current + a small stretch, informed by user expectations and cost. |
| One SLO or many? | Few, per journey. Composite SLOs only with clear ownership. |
| Page or ticket? | Burn rate high over short window: page. Slow burn: ticket. |
| Include planned maintenance? | Decide and document (usually excluded from the SLI with a recorded maintenance window). |
| Dependencies? | Do not silently inherit a dependency's failures: either include them (and own the consequence) or define a degraded experience SLI. |

## Verification

- SLI computed from real telemetry (not manually).
- Target agreed with the service owner and product.
- Error budget policy documented and known.
- Burn-rate alert fires on an injected failure within the expected time and does not fire on normal traffic.
- Dashboard shows budget and contributors.
- Monthly review happens.

## Common Mistakes

- **100% SLO** (impossible, removes all agency).
- **Averaging latency** instead of measuring the proportion within a threshold.
- **Server-side-only measurement** when users fail at the edge.
- **Vanity SLOs** nobody acts on.
- **Too many SLOs**, no ownership.
- **Alerting on CPU (cause)** instead of burn rate (symptom) - pages without user impact.
- **SLA == SLO** with no margin.
- **Excluding errors silently** to keep the number green.
- **Budget policy written after the outage** and never used.
- **SLO window too short to mean anything** (or too long to catch a burn).
- **No dependency strategy**: one flaky downstream burns every upstream's budget.

## Security Considerations

- SLI labels must not contain user identifiers, emails, or tokens (cardinality and privacy).
- Security incidents are not just availability; define a separate security SLO/response path (detection time, patch time) rather than folding them into availability.
- Telemetry used for SLOs has retention and access policies.
- An attacker can burn your error budget deliberately (DoS): rate limits and abuse detection are part of reliability.
- Status page and SLO reporting to customers are communications with legal implications - align with the SLA.

## Deliverables

- SLI/SLO specification per service.
- Error budget policy with named decision-maker.
- Burn-rate alert rules and dashboard.
- Measurement pipeline.
- Monthly review process.

## Completion Criteria

- [ ] User-centric SLIs defined and measured from telemetry.
- [ ] SLO targets agreed, not 100%, tiered by criticality.
- [ ] Error budget policy documented with consequences and owner.
- [ ] Multi-window burn-rate alerts tested against injected failure.
- [ ] SLA (if any) looser than the SLO.
- [ ] Dashboard shows budget and top contributors.
- [ ] Monthly review cadence established.
