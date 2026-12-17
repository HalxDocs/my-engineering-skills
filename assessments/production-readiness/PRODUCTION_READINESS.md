# Production Readiness Assessment

> Companion to the `production-readiness-review` playbook and `templates/service-readiness-review`. Self-assessment, not certification.

## Scoring

Each item: **0** = absent, **1** = partial, **2** = complete with evidence, **N/A** = not applicable with reason.

- READY: >= 85% of applicable points **and** all blocking items satisfied.
- READY WITH CONDITIONS: 70-85% or non-blocking gaps with owner and date.
- NOT READY: < 70% or any blocking item unsatisfied.

## Blocking Items (any failure = not ready)

- [ ] Backup restore demonstrated for stateful data
- [ ] Deploy rollback demonstrated
- [ ] Named owner and on-call path
- [ ] No open critical/high security finding without accepted risk
- [ ] SLO + symptom alerts for customer-facing service
- [ ] Migration is reversible or has a tested forward-fix
- [ ] Bounded resources (limits, timeouts, quotas)

## Reliability (weight 3)

- [ ] SLO defined, dashboard live
- [ ] Multi-zone replicas, PDB, topology spread
- [ ] Timeouts, retries with jitter, circuit breakers
- [ ] Load test at 2x expected peak with headroom
- [ ] Degraded mode defined and tested (dependency down)
- [ ] Graceful shutdown tested

## Security (weight 3)

- [ ] Threat model reviewed; top risks mitigated
- [ ] Object-level authorization tested across tenants
- [ ] Secrets externalized; none in repo/logs
- [ ] Dependencies scanned; images signed
- [ ] Input bounds; rate limits; TLS
- [ ] Audit logging for sensitive actions

## Data (weight 3)

- [ ] Classified; encryption; retention/deletion
- [ ] Backups tested (date: )
- [ ] Migration expand/contract; compatible with old app
- [ ] Integrity checks / reconciliation

## Observability (weight 2)

- [ ] Metrics (RED/USE), structured logs, traces
- [ ] Alerts actionable with runbooks
- [ ] Dashboards answer on-call questions

## Operations (weight 2)

- [ ] Runbooks tested by a non-author
- [ ] Escalation directory
- [ ] Deploy via standard pipeline; no manual prod mutation
- [ ] Capacity/cost owner

## Documentation (weight 1)

- [ ] README, design doc/ADR, runbook, API reference

## Results

| Area | Score | Evidence |
| --- | --- | --- |
| Reliability | /12 | |
| Security | /12 | |
| Data | /8 | |
| Observability | /6 | |
| Operations | /8 | |
| Documentation | /2 | |

Findings and conditions are recorded in `templates/service-readiness-review/SERVICE_READINESS_REVIEW.md`.
