---
name: disaster-recovery
description: Recover from region, cluster, or data loss - declare, protect remaining data, choose failover or restore, verify integrity, and reconcile.
license: MIT
metadata:
  halx:
    category: playbooks
    version: 0.1.0
    maturity: reviewed
    tags: [playbook, disaster-recovery, backup, restore, failover, rto, rpo, region-loss, corruption]
    last_reviewed: "2026-12-16"
    references:
      - https://www.postgresql.org/docs/current/continuous-archiving.html
      - https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-workloads-on-aws.html
---

# Disaster Recovery Playbook

## Purpose

Restore service and data after a large-scale loss - region outage, cluster destruction, database corruption, ransomware, or catastrophic operator error - within agreed RTO/RPO, without destroying the last good copy.

## When to Use

Trigger when:

- A whole region, cluster, or primary database is unavailable beyond normal failover.
- Data is corrupted or deleted at scale (bad migration, bug, operator error).
- Ransomware or destructive attack (run security-incident-response in parallel).
- Provider-wide outage affecting multiple systems.
- Backups are the only remaining copy.

When not to use:

- A single pod/node failure - normal Kubernetes/HA handles it.
- A single table error - use targeted restore/PITR, not a full DR.
- You have not tested any restore - you are still in this playbook, but expect it to be slow and risky; document that.

## Severity and Goals

Define per system, in advance:

| System | RTO (recover within) | RPO (max data loss) | Strategy |
| --- | --- | --- | --- |
| Payments DB | 1 h | 5 min | PITR + warm standby |
| API cluster | 30 min | 0 | Multi-zone + re-deploy from GitOps |
| Analytics warehouse | 24 h | 1 day | Restore from snapshot |
| Object storage | 4 h | 15 min | Versioning + cross-region replication |

RTO and RPO are contracts with the business, not aspirations. If backups only exist in the same region as the data, your real RPO is "everything since the region died".

## Roles

| Role | Responsibility |
| --- | --- |
| DR commander (IC) | Declares, chooses strategy, owns the timeline |
| Data owner | Decides restore point/data-loss acceptance |
| Infrastructure lead | Executes failover/restore, verifies |
| Application lead | Re-deploys, verifies functionality |
| Security lead | If the cause is an attack; evidence preservation |
| Communications | Status page, stakeholders, customers |

## Required Information (available before an emergency)

- RTO/RPO per system and the business owner.
- Backup inventory: location, retention, encryption keys (accessible without the lost region!), last verified restore date.
- Restore procedures, tested, with exact commands.
- Failover runbook and DNS/traffic switch procedure.
- Dependencies and their DR posture (databases, queues, object storage, identity provider, secret manager).
- Contact directory (including vendors) and out-of-band communication method.
- Cost implications of failover (egress, duplicate resources).

The most common DR failure is that the backups exist but the keys, credentials, or procedure do not.

## Procedure

### 1. Assess and declare (0-15 min)

- Is it really a disaster? Which systems, which regions, which data?
- Partial outage vs total: scope it with dashboards and provider status.
- Declare DR severity, open the channel, assign roles.
- If the cause is an attack, preserve evidence and involve security.

### 2. Protect what remains (immediately)

- **Freeze writes** to affected systems where possible - corruption or a runaway process can destroy the surviving copy.
- Stop automated jobs, migrations, and deletion processes.
- Take a snapshot of the current state *before* any restore (even corrupt data may be needed for forensics).
- Verify you are not restoring over the only good copy.
- Do not delete anything until the recovery is verified.

### 3. Choose the strategy

| Situation | Strategy |
| --- | --- |
| Region down, standby healthy | Fail over traffic + promote replica (watch for split brain) |
| Primary database destroyed | Restore base backup + WAL to the chosen point (PITR) |
| Data corrupted but DB up | Point-in-time restore to a new instance, verify, then switch |
| Ransomware | Security playbook first; restore from immutable/offsite backups; assume credentials compromised |
| Accidental deletion | Restore the object/table, not the whole system, if possible |
| Multiple systems | Recover in dependency order (identity, secrets, data, then apps) |

Record the decision and the rationale.

### 4. Execute the recovery

- Follow the tested runbook; if it is not tested, go slowly and verify every step.
- Prefer restoring to a **new** environment, verifying, then switching traffic - never restore in place over the only copy.
- Restore secrets/keys first (you need them for everything else).
- Verify data integrity before cutover: row counts, checksums, application-level smoke tests, latest expected transaction present.
- Switch traffic deliberately (DNS with low TTL, load balancer, failover manager) and confirm.
- Keep the old environment isolated but intact until the new one is verified.

### 5. Verify

- Key user journeys work end-to-end.
- Data is as expected: the last known-good transaction exists; nothing newer is silently missing.
- Writes flow to the new primary; no split-brain writers.
- Replication/backups resumed for the new environment.
- Monitoring and alerts point to the new environment.

### 6. Communicate

Status page: investigating -> identified -> restoring -> monitoring -> resolved. Give honest data-loss statements only after verification, and let legal/counsel review statements about customer data.

### 7. Reconcile and follow up

- Identify the data-loss window; reconcile with sources (statements, upstream systems, customer reports).
- Notify affected customers per policy.
- Postmortem: why did it happen, why did backups/restore take this long, what was untested?
- Re-test the restore procedure and schedule a game day.

## Decision Points

| Decision | Rule |
| --- | --- |
| Fail over or wait? | Fail over if the outage exceeds RTO or data is at risk; waiting risks more loss. |
| Which restore point? | Latest verified good point; data owner accepts the loss window in writing. |
| In-place or new environment? | New, unless impossible - preserves the evidence and the fallback. |
| Split-brain risk? | Fence the old primary (STONITH, revoke credentials) before promoting a new one. |
| Restore everything or the affected subset? | Smallest safe scope; full DR only when necessary. |
| Ransomware? | Security process; no ransom decision by engineering alone. |
| Costs? | Commander decides with the business owner; recovery first, cost review after. |

## Safety Considerations

- Never restore over the last remaining copy.
- Snapshot before restoring.
- Fence old writers before promotion (split brain can corrupt both sides).
- Verify encryption keys and credentials are available before deleting anything.
- Do not rush destructive cleanup to "get back to green".
- Keep a written log of every command; DR is where memory fails.
- Watch out for stale DNS/caches after switchover.

## Escalation

Escalate to executives for prolonged outage, confirmed data loss, or ransom decisions; to counsel for customer-data statements; to vendors for backup media or provider issues; to security for attacks. If the team is exhausted, hand off explicitly - DR can take hours.

## Deliverables

- DR log: timeline, decisions, commands, results.
- Restored environment with verification evidence.
- Data-loss assessment and reconciliation record.
- Customer/stakeholder communication record.
- Postmortem and follow-up actions (backup, runbook, monitoring, architecture).

## Completion Criteria

- [ ] Remaining data protected; nothing deleted prematurely.
- [ ] Strategy chosen and recorded.
- [ ] Recovery to a verified environment completed.
- [ ] Data integrity and key journeys verified.
- [ ] No split-brain writers; old environment fenced.
- [ ] Backups and monitoring resumed.
- [ ] Data-loss window assessed and communicated per policy.
- [ ] Postmortem scheduled with actions.

## Follow-Up Actions

- Test the restore again within 30 days.
- Fix the gap that made this slow (missing keys, untested runbook, same-region backups).
- Run a game day: simulate region loss and measure actual RTO.
- Update RTO/RPO with the business using measured numbers.

## Failure Modes and Anti-Patterns

- **Backups in the same region/account** as the data.
- **Never restoring until you need to.**
- **Encryption keys or credentials stored only in the lost region.**
- **Restoring over the last good copy.**
- **Split brain**: old primary still writing after a new one is promoted.
- **Deleting the damaged environment** before evidence is captured.
- **Hero marathon** - one exhausted engineer holding the whole recovery.
- **Claiming an RTO** that was never measured.
- **A DR plan that ignores dependencies** (identity provider, DNS, secret manager, artifact registry).
- **Testing the backup, not the restore.**
- **Assuming failover is automatic** when it is not.
- **No communication**, so stakeholders escalate into the recovery channel.

## Security Considerations

- Backups contain all data and often keys: encrypt them, restrict access, and audit deletion rights.
- For ransomware, assume credentials are compromised: restore from immutable/offsite copies, rotate credentials, and involve security and legal before any public statement.
- Verify a restored environment before exposing it - debug endpoints, default credentials, and stale configuration are common after a rushed restore.
- Customer-data-loss statements are legal communications: counsel reviews them.
- Keep the DR channel and logs access-controlled; they can contain production data.
