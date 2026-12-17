# Incident Report: <short title>

- **Incident id:** INC-YYYYMMDD-NN
- **Severity:** SEV1 | SEV2 | SEV3
- **Status:** investigating | mitigated | resolved
- **Started (UTC):** detected at / actual start
- **Resolved (UTC):**
- **Duration:**
- **Incident Commander:**
- **Services affected:**

## Impact

- Users affected (count or estimate, basis for estimate):
- Capability affected:
- Money/data/security impact:
- Customer-visible duration:

## Summary

Two or three sentences: what happened, what users experienced, how it was mitigated.

## Timeline (UTC)

| Time | Event |
| --- | --- |
| 10:02 | Alert `checkout-error-rate` fired |
| 10:05 | Incident declared SEV2, IC @... |
| 10:12 | Hypothesis: deploy 1.42.0; rollback approved |
| 10:15 | Rollback started |
| 10:22 | Error rate back to baseline |
| 10:40 | Incident resolved |

## Detection and Response Assessment

- How was it detected? (alert/manual/customer)
- Time to detect / declare / mitigate / resolve:
- Did the runbook help?
- What slowed us down?

## Mitigation and Resolution

What was changed (deploy rollback, flag, failover, data fix), with links.

## Data Integrity Check

- [ ] No missing writes
- [ ] No duplicates
- [ ] Reconciliation performed / not needed because:

## Root Cause (preliminary)

See postmortem for the full analysis.

## Communications

- Status page updates:
- Stakeholders notified:

## Evidence

Links: dashboards, logs, traces, dumps, deploy diff (redacted).

## Follow-Up

| Action | Type (prevent/detect/mitigate) | Owner | Due |
| --- | --- | --- | --- |
