# Runbook: <alert or task>

- **Owner:**
- **Last verified:** YYYY-MM-DD by
- **Service:** link to service page
- **Alert:** exact alert name

## Symptoms

What the operator sees (alert text, dashboard, user reports).

## Impact

Who is affected and how badly. Severity guidance.

## First 5 Minutes

1. Acknowledge the page; open the dashboard: <link>
2. Verify impact: <query/metric>
3. Is a recent deploy implicated? `kubectl rollout history` / deploy page: <link>
4. Mitigate (choose):
   - Roll back: `<exact command>`
   - Disable flag: `<exact command>`
   - Fail over: `<exact command>` (requires: <conditions>)
5. Declare an incident if user impact continues: see production-incident-response.

## Diagnosis

| Check | Command | Expected | If abnormal |
| --- | --- | --- | --- |
| | | | |

## Remediation

Exact commands with expected output and rollback for each. Mark destructive steps clearly.

## Escalation

| When | Who | How |
| --- | --- | --- |
| 10 min no progress | secondary on-call | page |
| Data loss suspected | IC + data owner | ... |
| Vendor outage | account manager | ... |

## Rollback

Steps and validation after rollback.

## Post-Incident

- [ ] Remove temporary mitigations
- [ ] Open postmortem if SEV1/2
- [ ] Update this runbook with what was missing
