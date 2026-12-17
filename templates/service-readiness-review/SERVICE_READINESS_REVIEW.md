# Service Readiness Review: <service>

- **Owner:**
- **Date:**
- **Reviewers:** SRE | Security | Data | On-call lead
- **Decision:** READY | READY WITH CONDITIONS | NOT READY
- **Decision owner:**

## Evidence Pack

| Item | Link | Status |
| --- | --- | --- |
| Design doc / ADR | | |
| SLOs + dashboard | | |
| Alert rules + runbook | | |
| Load test + capacity plan | | |
| Threat model + security review | | |
| Data classification + retention | | |
| Backup/restore test (date) | | |
| Migration + rollback plan | | |
| Deploy/rollback procedure | | |
| On-call + escalation | | |
| Cost estimate | | |

## Checklist

### Reliability
- [ ] SLO defined and measured
- [ ] Multi-zone replicas, PDB, spread
- [ ] Timeouts, retries, circuit breakers, bulkheads
- [ ] Capacity headroom at 2x peak
- [ ] Graceful degradation defined

### Observability
- [ ] Metrics (RED/USE), logs structured, traces propagated
- [ ] Symptom alerts with runbooks
- [ ] Dashboards answer the on-call's questions

### Security
- [ ] Threat model reviewed; top risks mitigated
- [ ] Object-level authorization tested (cross-tenant)
- [ ] Secrets externalized; dependencies scanned
- [ ] Rate limits and body limits
- [ ] Supply chain: signed images, pinned deps

### Data
- [ ] Classified, encrypted, retained/deleted per policy
- [ ] Backup restore demonstrated (not just configured)
- [ ] Migration expand/contract, reversible

### Operations
- [ ] Deploy and rollback demonstrated
- [ ] On-call owner, secondary, escalation
- [ ] Runbooks tested by someone who did not write them
- [ ] Incident process known

### Cost / Compliance
- [ ] Cost estimate and owner
- [ ] License/privacy/contract review

## Findings

| # | Finding | Blocking? | Owner | Due |
| --- | --- | --- | --- | --- |

## Conditions

| Condition | Owner | Due | Verified |
| --- | --- | --- | --- |

## Decision Record

Rationale, dissent, and risk acceptances (named acceptor, expiry).
