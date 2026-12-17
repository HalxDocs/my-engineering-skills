# Operational Standard

## Before Launch

- SLOs defined (at least availability and latency for user-facing services) and measured.
- Dashboards: golden signals per service; dependency health.
- Alerts: symptom-based, every page has a runbook, owner, and escalation path.
- Runbooks tested by someone who did not write them.
- Capacity plan from a load test with headroom.
- Deploy and rollback demonstrated.
- Backup restore demonstrated for stateful data.
- On-call owner, secondary, and escalation directory.
- Production readiness review completed (see playbooks).

## Every Change

- Through CI (tests, scan, build) and reviewed.
- Deployed via the standard pipeline (GitOps), not manual mutation.
- Reversible or has an explicit rollback plan; rollback criteria stated before deploy.
- Canary/gradual rollout for risky changes; monitor SLIs for the bake time.
- Database changes expand/contract and are backward compatible.

## During Operation

- Change freeze rules during incidents and peak events.
- Alerts acknowledged; noisy alerts ticketed and fixed - page volume within target.
- Capacity, cost, certificate and dependency expiry reviewed monthly.
- Error budget reviewed; policy enforced when exhausted (release freeze for reliability work).
- Access least-privilege; production access audited.

## Incidents

- Declare early, follow `production-incident-response`, communicate, mitigate before root-cause.
- Preserve evidence; no destructive fixes without approval.
- Postmortem for SEV1/2 within 5 business days; action items tracked to closure.
- Security incidents follow the separate process and counsel-led notification.

## After Incidents

- Lessons feed tests, alerts, runbooks, and design changes.
- Recurs if the same class happens twice: treat as a design problem.

## Metrics That Matter

SLI/SLO, error budget, deploy frequency and change failure rate, time to restore, page volume per shift, backup restore date, mean time to patch critical vulnerabilities, open action items from postmortems.

Vanity metrics (total requests, uptime averaged over a year) are not operational evidence.

## Review Cadence

| Review | Frequency |
| --- | --- |
| SLO/error budget | Monthly |
| Alert quality / on-call load | Monthly |
| Backup restore | Quarterly |
| Access review | Quarterly |
| Runbook accuracy | Per change + quarterly |
| Dependency patching | Per SLA |
