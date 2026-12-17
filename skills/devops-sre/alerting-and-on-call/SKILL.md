---
name: alerting-and-on-call
description: Design alerts and on-call that people can sustain - symptom-based paging, burn rates, runbooks, escalation, and postmortems.
license: MIT
metadata:
  halx:
    category: devops-sre
    version: 0.1.0
    maturity: reviewed
    tags: [sre, alerting, on-call, incident-response, runbooks, paging, postmortem]
    last_reviewed: "2026-12-16"
    references:
      - https://sre.google/sre-book/monitoring-distributed-systems/
      - https://sre.google/workbook/alerting-on-slos/
      - https://response.pagerduty.com/
---

# Alerting and On-Call

## Mission and Scope

Make paging meaningful and sustainable: alerts that fire only when a human must act, with enough context to act, routed to an owner who can act, supported by runbooks, escalation, and a blameless postmortem process that actually reduces future pages.

## When to Use

Use when:

- Setting up alerting for a new service.
- On-call is noisy, exhausted, or ignored.
- Writing runbooks or incident-response process.
- Reviewing alert rules or paging policy.
- After an incident, to prevent recurrence.

When not to use:

- Designing SLOs (see `slo-and-error-budgets` - but alerts consume them).
- Building the observability pipeline (`observability-and-telemetry`).
- A live incident - use the incident-response playbook in `playbooks/` once it exists; this skill informs its design.

## Required Inputs

- SLOs and error budgets per service.
- Service ownership and escalation paths.
- Existing alert inventory, page volume, and response times.
- Runbook locations.
- Severity definitions agreed across the org.

## Principles

1. **Page only for urgent, actionable, human-required problems.** If a machine or a known retry can fix it, do not page.
2. **Alert on symptoms, not causes.** Users feeling errors/slowness is what matters; CPU 90% alone is not a page.
3. **Every page must have a runbook.** No runbook, no page.
4. **Every alert has an owner.** Unowned alerts get deleted.
5. **Erring alerts are worse than missing ones?** No - but noisy alerts destroy trust. Both matter; start sensitive, then tune ruthlessly.
6. **The on-call must be able to act**: access, context, authority, and backup.
7. **Sustainable load**: a target of <= 2 pages per 12-hour shift; every noisy alert is a bug with an owner.

## Alert Tiers

| Tier | Delivery | Criteria | Examples |
| --- | --- | --- | --- |
| Page | Pager, immediate | User impact now, needs a human now | SLO burn, total outage, data loss risk, security incident, payment failures |
| Ticket | Issue tracker | Needs work soon, not now | Disk trending full in 3 days, certificate expiring, queue lagging slowly, budget at 50% |
| Record | Dashboard only | Informational | Deploy markers, capacity trend, error-budget remaining |

If you cannot decide between page and ticket, it is a ticket.

## Workflow

### 1. Inventory and triage existing alerts

For each alert ask:

- Does it indicate user impact?
- Is it urgent?
- Is it actionable by the responder?
- Is it owned?
- Has it ever been useful (did it lead to an action)?

Delete or demote the rest. Alert debt is like code debt but noisier.

### 2. Design page-worthy alerts

```yaml
# Multi-window burn rate: page only if BOTH short and long windows exceed the threshold.
- alert: CheckoutErrorBudgetFastBurn
  expr: |
    (job:slo_error_ratio:rate1h{service="checkout"} > (14.4 * 0.001))
    and
    (job:slo_error_ratio:rate5m{service="checkout"} > (14.4 * 0.001))
  for: 2m
  labels: { severity: page, owner: checkout, tier: "1" }
  annotations:
    summary: "Checkout is burning error budget 14x (1h)"
    impact: "Users cannot complete purchases"
    runbook: https://runbooks.example.com/checkout/high-error-rate
    dashboard: https://grafana.example.com/d/checkout
```

Also page on: total availability loss, data-loss indicators, security events with a defined process, and dependency loss that users feel.

Threshold-ish saturation alerts (disk, memory, connection pool) usually belong to ticketing unless the failure is imminent.

### 3. Write the runbook

```markdown
# Runbook: checkout high error rate
## Symptom / alert
## User impact
## First 5 minutes (verify, declare, mitigate)
- Check dashboard: error rate by upstream dependency.
- If a recent deploy is implicated: rollback (command).
- If a dependency is down: enable degraded mode / circuit breaker (command).
## Diagnosis
## Remediation (exact commands, expected output)
## Escalation (who, when)
## Rollback
## Post-incident
```

Commands must be copy-pasteable and safe (no destructive defaults). Test the runbook during a game day.

### 4. Define severity and escalation

```text
SEV1: major user impact / data loss / security - page primary + secondary + IC, exec comms.
SEV2: significant degradation - page primary, notify secondary.
SEV3: minor/degraded - ticket or business-hours page.
SEV4: internal only - ticket.

Escalation: primary 5 min -> secondary 10 min -> engineering manager 15 min.
```

Roles during an incident: Incident Commander (decides), Operations lead (acts), Communications lead (updates stakeholders/status page), Scribe (timeline). Small teams combine roles but keep the functions.

### 5. Make the page actionable

Alert content must include: what is broken, user impact, when it started, dashboard link, runbook link, recent changes, and how to silence/ack. If the responder needs five minutes to figure out what the alert means, the alert is incomplete.

### 6. On-call hygiene

- Rotation with a secondary, handoff notes, and a documented escalation policy.
- Follow-the-sun or compensated rotations across time zones where possible.
- Access ready before the shift: dashboards, credentials (break-glass), deploy permissions, runbooks.
- Page volume reviewed monthly; every noisy alert gets a ticket.
- No hero culture: tired responders make mistakes; postmortems focus on systems.
- New engineers shadow before taking primary.
- Paging outside hours must be justified by actual urgency.

### 7. Incident lifecycle

```text
Detect -> Declare (severity, IC) -> Mitigate (rollback/flag/failover) ->
Communicate (status page cadence) -> Resolve -> Postmortem -> Action items -> Verify closure
```

Mitigate before root cause. The postmortem happens after, not during.

### 8. Postmortem process

Blameless and evidence-based:

```markdown
## Summary
## Impact (users, duration, money, data)
## Timeline (UTC, from alerts/logs/chat)
## Contributing factors (plural - no single "human error")
## What went well / poorly / lucky
## Action items (owner, due date, type: prevent/detect/mitigate)
```

Track action items to completion; an incident that repeats because items were never done is a process failure. Share learnings broadly.

### 9. Test the system

- Game days: inject a failure, observe detection and response, time to mitigate.
- Alert rule unit tests (e.g. `promtool test rules`).
- Verify routing, escalation, and that the on-call can actually receive and act.
- Review silences - permanent silences are hidden outages.

## Decision Guide

| Question | Rule |
| --- | --- |
| Page or ticket? | Human, urgent, user-impacting -> page. Else ticket. |
| Threshold or burn rate? | Burn rate for SLO-based paging; thresholds for imminence (disk full in 1 h) or hard failures. |
| Which window? | Short (5m/1h) for fast detection AND long (5m/1h pairs) to avoid flakes. |
| Who owns? | The team that can fix it, not the platform team by default. |
| Alert on CPU? | Only if it predicts imminent user impact; otherwise dashboard. |
| Auto-remediate? | Only for safe, reversible actions with audit and a circuit breaker. |
| Silence? | Time-boxed, with a reason and an owner - never permanent. |

## Verification

- Every page has a runbook, owner, and actionable context.
- Inject a failure: detection within the SLO's target time; alert routed correctly.
- Page volume below target per shift for a month.
- Escalation tested (primary unavailable -> secondary paged).
- Runbook executed by someone who did not write it.
- Silences reviewed; no permanent ones.
- Postmortem action items tracked to closure.
- On-call can access tools and deploy without hunting.

## Common Mistakes

- **Paging on causes** (CPU, disk) without user impact.
- **Alerts without runbooks or owners.**
- **Alert storms** (no grouping/dedup/inhibition).
- **Every exception pages** - log-only errors should not.
- **Permanent silences.**
- **No secondary / escalation dead ends.**
- **Threshold alerts that flap.**
- **Paging the platform team for every service's errors.**
- **Postmortems without action items or blame-focused ones.**
- **On-call without deploy access or context.**
- **Alert fatigue normalised** ("that one always fires, ignore it").
- **No game days** - the first real test is a real incident.

## Security Considerations

- Security incidents need their own severity and routing (often a separate on-call/security team) - do not bury them in generic error pages.
- Alert and incident channels may contain secrets/PII: restrict access and redact when sharing postmortems.
- Runbooks with credentials are a liability - reference secret managers, never embed secrets.
- Break-glass access must be audited and time-boxed.
- Status page communications are public: coordinate before posting details of a security event.
- A compromised pager/notification channel is a denial-of-service on response - protect accounts with MFA.

## Deliverables

- Alert inventory with tier, owner, runbook, and justification.
- SLO burn-rate rules and routing.
- Runbooks per page-worthy alert.
- On-call rotation, escalation policy, and access checklist.
- Incident severity definitions and roles.
- Postmortem template and action-item tracker.
- Game-day schedule.

## Completion Criteria

- [ ] Every page is urgent, actionable, human-required, and owned.
- [ ] SLO burn-rate alerts with multi-window conditions.
- [ ] Every paging alert has a tested runbook.
- [ ] Routing, escalation, and secondary verified.
- [ ] Page volume within target; noisy alerts ticketed.
- [ ] Incident severity and roles defined.
- [ ] Postmortem process blameless with tracked action items.
- [ ] Game days run and findings addressed.
- [ ] Silences reviewed; no permanent ones.
