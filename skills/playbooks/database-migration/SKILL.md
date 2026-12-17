---
name: database-migration
description: Change production data safely - expand/contract, batched backfills, lock analysis, tested rollback, and zero-downtime cutover.
license: MIT
metadata:
  halx:
    category: playbooks
    version: 0.1.0
    maturity: reviewed
    tags: [playbook, database, migration, schema-change, backfill, zero-downtime, rollback]
    last_reviewed: "2026-12-16"
    references:
      - https://www.postgresql.org/docs/current/sql-altertable.html
      - https://github.com/github/gh-ost
      - https://martinfowler.com/bliki/ParallelChange.html
---

# Database Migration Playbook

## Purpose

Change a production schema or data set safely: no surprise downtime, no data loss, a tested rollback (or a deliberate forward-fix), and evidence that the application works before, during, and after.

## When to Use

Use for:

- Adding/removing/renaming columns, indexes, constraints, tables.
- Backfilling or transforming data.
- Changing types, partitioning, or engines.
- Database engine major upgrades or moving between databases/services.

When not to use:

- A read-only query or a local dev database.
- Trivial changes on a brand-new service with no users - still use migrations, but the review can be light.
- Data fixes that are one-row corrections - normal change process (but destructive edits still need care).

## Roles

| Role | Responsibility |
| --- | --- |
| Migration owner | Writes the migration, runs the rehearsal, owns the rollout |
| Reviewer | Schema/data correctness and lock analysis |
| Database operator/DBA | Production execution, monitoring, backup verification |
| App owner | Compatibility during the transition |
| Data owner | Sign-off for destructive changes or retention impact |
| On-call | Watches during the window, executes rollback |

## Required Information

```text
- Current and target schema; row counts and table sizes
- App compatibility matrix: old app + new schema, new app + old schema
- Lock analysis: which locks, how long, estimated duration at production size
- Rehearsal results on a production-like snapshot (timing, locks)
- Backup: taken when, restore tested?
- Rollback: exact steps or forward-fix plan
- Maintenance window (if any) and customer communication
- Monitoring: replication lag, locks, error rate, latency
```

## Classify the Change

| Class | Example | Danger | Strategy |
| --- | --- | --- | --- |
| Additive | new nullable column, new table, new index | Low (locks) | Expand, deploy, later use |
| Transformative | rename/move data, split column | Medium | Expand/contract with dual write |
| Destructive | drop column/table, tighten constraint | High | Contract after old code is gone; backup + sign-off |
| Backfill | populate column for existing rows | Medium | Batched, idempotent, throttled |
| Engine move | version upgrade, new database | High | Replica/dual-run, tested cutover |

## Procedure

### 1. Design the end state and the steps

Use expand/contract (parallel change):

```text
1. EXPAND:  add new column/table (nullable, no default rewrite), deploy
2. DUAL:    app writes both old and new; backfill existing rows
3. VERIFY:  compare old vs new (counts, checksums, sampled rows)
4. SWITCH:  app reads new; keep writing both
5. CONTRACT: stop writing old; drop old column/table after a grace period
```

Never combine expand and contract in one deploy.

### 2. Analyze locks and timing

- `lock_timeout` for every DDL (e.g. 3 s) and retry; a blocked DDL blocks everything behind it.
- `CREATE INDEX CONCURRENTLY` (cannot run in a transaction).
- `ALTER TABLE ADD COLUMN` with a non-volatile default is metadata-only in modern PostgreSQL; volatile defaults rewrite the table.
- `SET NOT NULL` scans - use a validated CHECK first.
- Test on a production-size snapshot: measure duration and lock waits.

### 3. Rehearse

- Restore a production-like snapshot (anonymized where required).
- Run the full sequence including app compatibility (old binary + new schema).
- Measure: duration per step, locks, replication lag, disk growth.
- Record the exact commands in the runbook.

### 4. Pre-flight

- [ ] Backup taken and restore verified (or provider PITR window known)
- [ ] Replication healthy, lag low
- [ ] Disk headroom for rewrite/copy (2x table size for rewrites)
- [ ] No long-running transactions holding locks
- [ ] Change freeze during the window
- [ ] On-call aware and present
- [ ] Rollback decision criteria written

### 5. Execute

- DDL steps one at a time, in the runbook, with monitoring between.
- Backfill in batches (e.g. 1k-10k rows), each batch a short transaction, idempotent (`WHERE new_col IS NULL`), throttled by lag and load, resumable after failure.
- Watch: replication lag, lock waits, error rate, latency, disk.
- Stop conditions: lag > threshold, latency doubles, locks pile up, errors spike -> pause and re-plan.

### 6. Cutover

- Deploy the app version that reads the new shape.
- Keep dual writes during the observation window.
- Verify data parity continuously.
- Remove the old path only after the grace period and a final parity check.

### 7. Verify

- Row counts and checksums old vs new.
- App behaviour: tests, smoke tests, key user journeys.
- No errors in logs; latency normal; replication caught up.
- Constraints/indexes are valid (`pg_index.indisvalid`), no orphaned rows.
- Backfill complete (`WHERE new_col IS NULL` returns 0).

### 8. Contingencies

| Situation | Action |
| --- | --- |
| DDL blocked on a lock | Wait/retry with lock_timeout; never queue a second DDL behind it |
| Replication lag high | Pause backfill; resume after catch-up |
| Data mismatch | Stop cutover, investigate with sampled rows, keep dual write |
| App errors after switch | Roll back the app first (old path still works), then investigate |
| New column wrong | Forward-fix or drop the new column (additive rollback) |
| Destructive step failed | Restore from backup or forward-fix; data owner decides |

Remember: rolling back an additive step is easy; rolling back a destructive one requires the backup.

## Decision Points

| Decision | Rule |
| --- | --- |
| Online or window? | Online by default; window only if locks cannot be avoided and communication is done |
| Batch size | Start small, increase while lag stays low |
| Rollback or forward-fix | Rollback if the old path is intact; forward-fix if destructive work has begun |
| Cutover timing | Low-traffic, team available, after a successful rehearsal |
| Drop old data | After old code is gone + grace period + backup + data-owner sign-off |

## Safety Considerations

- Never run destructive DDL without a verified backup and named sign-off.
- One DDL at a time; monitor between.
- Do not edit migration history already applied in production (flyway/goose checksums will fail) - add a new migration.
- Take a snapshot before large backfills.
- Test the rollback path, not just the forward path.
- Do not run migrations from every app replica at startup.

## Escalation

Escalate to the data owner on data loss/corruption risk, to the IC if production is degraded during the window, and to vendor support for engine-level issues. Stop and reassess rather than improvising under pressure.

## Deliverables

- Migration scripts (expand, backfill, contract) in version control.
- Rehearsal record with timings and locks.
- Runbook with exact commands, monitoring, stop conditions, rollback.
- Parity verification queries and results.
- Post-migration report (duration, issues, follow-ups).

## Completion Criteria

- [ ] Expand/contract sequence with old and new app compatible.
- [ ] Lock analysis and rehearsal at production scale.
- [ ] Backup verified; rollback or forward-fix documented.
- [ ] Backfill idempotent, batched, throttled, resumable, complete.
- [ ] Parity verified (counts, checksums, samples).
- [ ] Constraints/indexes valid; no orphan rows.
- [ ] Cutover observed; old path removed after grace period.
- [ ] Follow-up: drop legacy artifacts, update docs, review.

## Follow-Up Actions

- Remove transitional code and columns.
- Update schema documentation and query plans.
- Add a regression test at the data-access layer for the new shape.
- Review whether the migration took longer than rehearsed and why.

## Failure Modes and Anti-Patterns

- **DDL without `lock_timeout`** - a blocked migration blocks every query behind it.
- **Migrations run from every app replica at startup.**
- **Editing an already-applied migration** (checksum failures, divergent history).
- **One giant backfill transaction** - locks, bloat, replication lag.
- **Expand and contract in the same deploy** - old app breaks.
- **No parity check** before dropping the old shape.
- **Destructive step without a verified backup and sign-off.**
- **No rehearsal at production scale** - "it was fast on 1k rows".
- **Ignoring replication lag during backfill.**
- **Running during peak traffic** without a reason.
- **Rollback that was never tested.**
- **Reading from a replica during cutover** and seeing stale data.

## Security Considerations

- The migration role is least-privilege and separate from the application role; production access is audited and break-glass.
- Rehearsal snapshots contain production data: anonymize where required, store encrypted, and delete after use.
- Backups are encrypted and access-controlled - they contain everything.
- Destructive changes need data-owner approval and must respect retention and deletion obligations.
- Never paste production rows with PII into tickets, chat, or logs.
