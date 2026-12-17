---
name: data-deletion-and-retention
description: Delete and retain data responsibly - map every copy, honor holds and requests, purge replicas/caches/logs/backups, verify, and keep an audit trail.
license: MIT
metadata:
  halx:
    category: playbooks
    version: 0.1.0
    maturity: reviewed
    tags: [playbook, privacy, data-retention, deletion, gdpr, backups, audit, crypto-shredding]
    last_reviewed: "2026-12-16"
    references:
      - https://gdpr-info.eu/art-17-gdpr/
      - https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/individual-rights/individual-rights/right-to-erasure/
      - https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-88r1.pdf
---

# Data Deletion and Retention Playbook

## Purpose

Honor deletion requests and retention policies across **every** copy of the data - primary stores, replicas, caches, search indexes, queues, logs, traces, backups, warehouses, and third parties - while respecting legal holds, and leave an audit trail that proves what happened.

## When to Use

Use for:

- A user erasure or account-deletion request.
- Tenant offboarding or contract end.
- Expiry of data past its retention period.
- A wrong-data correction that requires deletion.
- Incident cleanup (exposed data, test copies of production data).
- Designing retention for a new data store.

When not to use:

- Routine row updates (that is normal application work).
- A live security incident - preserve evidence first (`security-incident-response`); deletion can wait and destroy evidence.
- Legal discovery - counsel directs what may be deleted.

## Roles

| Role | Responsibility |
| --- | --- |
| Data owner | Knows where the data lives and approves deletion |
| Privacy counsel | Interprets obligations, holds, and exceptions |
| Engineer executing | Implements and verifies deletion |
| Platform/DB operator | Backups, replicas, warehouses |
| Security | If the request relates to an incident |
| Auditor/compliance | Reviews the evidence record |

## Required Information

```text
- Data map/lineage: every system that stores or derives the data
- Retention schedule per data category and the legal basis
- Deletion request details (who, what, when, verified identity)
- Legal holds (litigation, investigation, regulatory minimums)
- Deletion SLA (e.g. 30 days for GDPR requests, subject to counsel)
- Backup policy (how long, immutable?, can single records be removed?)
- Third-party processors and their deletion terms
- Aggregation/anonymization alternatives
```

The data map is the hard part. If it does not exist, build it as part of this work - you cannot delete what you cannot find.

## Procedure

### 1. Locate every copy

Check each class:

| Class | Examples | Deletion approach |
| --- | --- | --- |
| Primary database | PostgreSQL rows, documents | Hard delete / anonymize in transaction |
| Replicas | Read replicas, failover | Propagate automatically; verify |
| Caches | Redis, CDN, in-process | Invalidate by key/namespace |
| Search/index | OpenSearch, vector DB | Delete by document id, rebuild if needed |
| Queues/streams | Kafka, SQS | Tombstone events; consumers honor them; retention expiry |
| Logs/traces/metrics | Aggregators | Retention expiry; avoid PII in logs in the first place |
| Warehouse/lake | Snowflake, S3 | DELETE/VACUUM or partition expiry |
| Object storage | S3/GCS | Versioning-aware delete (all versions) |
| Backups | Snapshots, PITR archives | Expire naturally, or exclusion lists / crypto-shredding |
| Third parties | Email, analytics, support tools | Processor APIs + contract terms |
| Derived data | ML features, aggregates | Recompute or delete; check whether it re-identifies |

### 2. Classify what must go, what must stay

- Delete: everything not required.
- Retain under legal hold: isolate, restrict access, document why.
- Retain for legal minimums (tax, financial records, fraud prevention): keep the minimum, with access control and a documented basis.
- Anonymize: if genuine anonymization is possible (irreversible, no re-identification), it may satisfy the purpose - counsel decides.
- Aggregates: only if non-identifying.

### 3. Execute safely

- Dry-run: count rows/documents/files first.
- Scope by immutable identity (user id, tenant id) - never by name/email alone without identity verification.
- Use transactions or idempotent deletion jobs; record progress so a retry cannot delete the wrong thing twice.
- Cascade deliberately: FKs with ON DELETE, soft-delete flags (then hard delete), outbox events to downstream systems.
- Async purge for large datasets with checkpoints.
- Verify identity/authorization of the requester before deleting anything.

### 4. Backups and the hard problem

You usually cannot surgically delete one record from an immutable backup. Accepted strategies:

- Rolling expiry: backups age out within a bounded window (document it).
- Exclusion list applied on restore: a maintained "do not restore" list (must be reliable).
- Crypto-shredding: per-subject encryption keys destroyed -> data unreadable even in backups (best for event stores and immutable logs).
- Document the residual period in the privacy notice and with counsel.

Never promise instant deletion from backups if the architecture cannot do it.

### 5. Verify

- Query every store again (SQL count, search, cache, object storage incl. versions).
- Restore a backup sample and confirm the strategy (exclusion/crypto-shred) works.
- Check downstream systems (analytics, email, support) - not just the primary DB.
- Keep the verification output in the audit record.

### 6. Record for audit

```markdown
Request id / legal basis / received date / verified identity
Data categories and systems located
Actions per system (deleted, anonymized, retained with reason) with timestamps
Operator and approver
Backup strategy and residual window
Verification evidence
Completion date
```

This record is often legally required. It contains the minimum personal data necessary - do not log the deleted contents.

### 7. Retention by design

For new stores: define category, purpose, retention period, deletion mechanism, and owner at creation. Automate expiry (partition drops, TTLs, lifecycle policies) rather than relying on future manual work.

## Decision Points

| Decision | Rule |
| --- | --- |
| Delete vs anonymize? | Counsel decides; anonymize only if irreversible and non-identifying. |
| Legal hold vs request? | Hold wins until counsel releases it; inform the requester per process. |
| Backups? | Expiry, exclusion, or crypto-shredding - agreed with counsel, documented. |
| Soft or hard delete? | Soft for UX/undo window, then a hard-delete job; never "soft-delete forever". |
| Third party? | Check the contract; deletion via their API; keep evidence. |
| Aggregates? | Only if they cannot re-identify; test with small cohorts. |
| Whole tenant? | Enumerate per system with a signed checklist; verify before offboarding completes. |

## Safety Considerations

- Never delete data under legal hold or needed for an active investigation.
- Verify the requester's identity; deletion is irreversible.
- Dry-run and count before executing; double-check environment (prod vs staging) and tenant.
- Idempotent, checkpointed jobs - a crashed purge must resume safely.
- Do not delete the audit record itself (or keep it per policy).
- Coordinate with the on-call and backup owners; a restore could resurrect deleted data.

## Escalation

Escalate to counsel for ambiguous legal obligations, holds, or regulatory deadlines; to the data owner for unclear lineage; to security if the request may relate to a breach or attacker action; to the platform team for backup/warehouse deletions.

## Deliverables

- Data map of systems holding the data.
- Executed deletions/anonymizations with per-system evidence.
- Backup strategy and residual window documented.
- Audit record retained.
- Retention automation for the future.

## Completion Criteria

- [ ] All systems located via the data map.
- [ ] Legal holds and retention obligations checked with counsel.
- [ ] Deletion/anonymization executed idempotently and scoped correctly.
- [ ] Backups handled by an agreed strategy.
- [ ] Third parties processed.
- [ ] Verification queries across all stores.
- [ ] Audit record complete with approver.
- [ ] Automated retention configured for ongoing data.

## Follow-Up Actions

- Update the data map/lineage.
- Add the store to the retention automation if it was manual.
- Review aggregate/derived data for re-identification risk.
- Re-test the backup strategy in the next restore drill.

## Failure Modes and Anti-Patterns

- **Deleting only the primary database row** while replicas, caches, search, logs, warehouse, and backups retain the data.
- **Soft-deleting forever.**
- **No data map**, so "done" cannot be verified.
- **No identity verification** or deleting the wrong tenant.
- **No dry-run**, hitting unexpected cascades.
- **Promising backup deletion the architecture cannot deliver.**
- **Missing a legal hold.**
- **No audit record.**
- **Re-identifiable aggregates** left behind.
- **PII in deletion-job logs.**
- **Third-party processors forgotten.**
- **Restoring a backup later** and resurrecting the data.

## Security Considerations

- Deletion tooling has enormous destructive power: least privilege, MFA, explicit approval, and audit logging.
- Verify the requester's identity - a stolen account requesting deletion is an attack on data integrity and availability.
- Audit records must contain the minimum personal data and be retained per policy.
- Legal holds must be enforceable and tamper-resistant.
- Backups that still contain the data for a window must remain encrypted and access-controlled.
- Never log the deleted content, only identifiers and counts.
- Coordinate with on-call and backup owners so a restore does not undo the deletion.
