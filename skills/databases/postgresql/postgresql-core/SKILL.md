---
name: postgresql-core
description: Operate PostgreSQL well - schema types, constraints, indexes, vacuum, connections, locks, backups, roles, and monitoring.
license: MIT
metadata:
  halx:
    category: databases
    subcategory: postgresql
    version: 0.1.0
    maturity: reviewed
    tags: [postgresql, database, mvcc, vacuum, indexes, connection-pooling, backup, rls]
    last_reviewed: "2026-12-16"
    references:
      - https://www.postgresql.org/docs/current/
      - https://wiki.postgresql.org/wiki/Don%27t_Do_This
      - https://www.postgresql.org/docs/current/runtime-config-resource.html
---

# PostgreSQL Core

## Mission and Scope

Use PostgreSQL correctly and operate it safely: schema design with real constraints, index strategy, MVCC/vacuum awareness, connection management, locking, backup/recovery, roles and row-level security, and monitoring. Query tuning has its own skill (`indexing-and-query-optimization`); isolation semantics are in `transactions-and-isolation`.

## When to Use

Use when:

- Designing a PostgreSQL schema or reviewing migrations.
- A database is slow, bloated, or running out of connections.
- Setting up roles, RLS, backups, or read replicas.
- Debugging locks, deadlocks, or "idle in transaction" issues.

When not to use:

- Non-Postgres engines (MySQL, SQLite, Redis) - their own skills.
- ORM-specific questions - the ORM skill plus this for the SQL underneath.

## Required Inputs

- PostgreSQL version (features differ: MERGE 15+, NULLS NOT DISTINCT 15+, generated columns, etc.).
- Workload: OLTP vs analytics, read/write ratio, concurrency.
- Data classification and tenancy model.
- Connection topology: app pools, pgbouncer, replicas.
- RPO/RTO for backups.

## Core Model

- **MVCC**: readers do not block writers; updates create new row versions; old versions remain until vacuum.
- **WAL**: every change is written ahead for durability and replication. `fsync=on` is non-negotiable.
- **Autovacuum**: needed for bloat control and transaction ID wraparound. Long transactions block it.
- **Process-per-connection**: each connection is a backend; connections are expensive. Pool aggressively.
- **Extensions**: `pg_stat_statements` (must-have), `pgcrypto`, `uuid-ossp`, `postgis`, `pg_trgm`.

## Workflow

### 1. Schema design

Types:

| Need | Use | Avoid |
| --- | --- | --- |
| Timestamp | `timestamptz` (UTC) | `timestamp` without time zone |
| Money | `numeric(12,2)` or integer minor units | `float`/`real` |
| Identifier | `bigint GENERATED ALWAYS AS IDENTITY` or `uuid` | `serial` (legacy), random UUIDv4 as PK (index bloat) |
| Short text | `text` + CHECK | `varchar(n)` habits from other DBs (no perf benefit) |
| Semi-structured | `jsonb` for truly dynamic attributes | `jsonb` for everything |
| Enum | lookup table or `text` + CHECK | PostgreSQL `enum` when values change often |
| Booleans/flags | `boolean` / `timestamptz` pairs | magic integers |

Constraints are correctness: `PRIMARY KEY`, `FOREIGN KEY` (with `ON DELETE` policy), `UNIQUE` (with `NULLS NOT DISTINCT` where needed), `CHECK`, `NOT NULL` by default. Add them at creation; backfilling later locks tables.

### 2. Index discipline

- Every FK needs an index on the referencing column (Postgres does not create one).
- Composite indexes follow equality-then-range-then-sort order.
- Partial indexes for filtered queries (`WHERE status = 'active'`).
- `INCLUDE` columns for index-only scans.
- GIN for `jsonb`/arrays/full-text, BRIN for time-ordered append-only tables, GiST for ranges/geo.
- Create in production with `CREATE INDEX CONCURRENTLY` (outside a transaction).
- Drop unused indexes - they slow writes. Find with `pg_stat_user_indexes.idx_scan = 0`.
- Over-indexing is a write-cost bug; under-indexing is a read-cost bug. Measure.

### 3. Vacuum and bloat

- Tune autovacuum for high-churn tables (`autovacuum_vacuum_scale_factor` lower, `autovacuum_vacuum_cost_limit` higher).
- Never leave a transaction open for minutes ("idle in transaction") - it holds back vacuum.
- Monitor `age(datfrozenxid)` for wraparound risk.
- Use `pg_stat_user_tables` (`n_dead_tup`, `last_autovacuum`) and `pgstattuple`/`pg_repack` for bloat (REINDEX CONCURRENTLY, pg_repack rather than VACUUM FULL on live tables).

### 4. Connections

```text
app pool (per replica) × replicas + migrations + admin + pgbouncer clients
must stay below max_connections (or pgbouncer max_client_conn).
```

- Use pgbouncer in transaction pooling for many app instances; note that transaction pooling breaks some session-level features (prepared statements in older drivers, advisory locks held across transactions, `SET` without `LOCAL`).
- App pool: `MaxOpenConns` small (10-25 per pod), `MaxIdle` equal, lifetime < server idle timeout.
- Kill idle sessions: `idle_in_transaction_session_timeout`, `idle_session_timeout`.
- `statement_timeout` per role/transaction; `lock_timeout` before DDL.

### 5. Locking and DDL

- `ALTER TABLE ... ADD COLUMN ... DEFAULT` is safe in modern versions (11+) for non-volatile defaults; adding constraints can scan or lock.
- `CREATE INDEX` locks writes; use `CONCURRENTLY`.
- `ALTER TABLE SET NOT NULL` requires a full scan unless a validated CHECK backs it (add CHECK NOT VALID, validate, then SET NOT NULL in 12+).
- Always set a `lock_timeout` for migrations (e.g. 3 s) and retry - a blocked migration blocks everything behind it.
- Inspect: `pg_locks`, `pg_blocking_pids()`, `pg_stat_activity`.

### 6. Backups and recovery

- Continuous WAL archiving + base backups for PITR (pgBackRest, WAL-G, managed service).
- Test restores regularly; an untested backup is a hope.
- Know your RPO (WAL archive interval) and RTO (restore time).
- Protect backups as strongly as the database (they contain everything).
- Logical dumps (`pg_dump`) for portability, not as the only recovery strategy.

### 7. Replication and read scaling

- Streaming replicas for reads/HA; monitor `pg_stat_replication` lag.
- Reads on replicas may be stale - route read-your-writes to primary.
- Failover tooling (Patroni, managed) needs fencing/witness thinking.
- Logical replication for migrations and selective sync.

### 8. Roles, privileges, RLS

```sql
CREATE ROLE app_user LOGIN PASSWORD '<from secret manager>';
GRANT CONNECT ON DATABASE app TO app_user;
GRANT USAGE ON SCHEMA app TO app_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA app TO app_user;
-- no DDL, no superuser
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON invoices
  USING (tenant_id = current_setting('app.tenant_id')::bigint);
```

- One role per service; no superuser for the app; revoke `PUBLIC` where possible.
- Set `search_path` explicitly (or use fully qualified names) to prevent shadowing attacks.
- RLS is defense in depth, not a substitute for application checks; the table owner bypasses it unless `FORCE ROW LEVEL SECURITY`.

### 9. Monitoring

`pg_stat_statements` (top by total time), `pg_stat_activity` (long queries, idle in transaction), locks, replication lag, connection saturation, cache hit ratio, deadlocks, temp file usage, autovacuum progress, disk growth, wraparound age.

## Decision Guide

| Question | Rule |
| --- | --- |
| UUID or bigint PK? | bigint identity unless distributed generation is required; then UUIDv7/ULID over v4. |
| jsonb or columns? | Columns for anything you query/constrain; jsonb for genuinely dynamic attributes. |
| Partitioning? | When table size/retention (drop old partitions) or vacuum cost justifies it; declarative range partitioning on time. |
| Read replicas? | When reads dominate and staleness is acceptable; route read-your-writes to primary. |
| ORM? | Fine for CRUD; drop to SQL for hot paths and locking. |
| pgbouncer? | When connection count is the bottleneck; understand pooling mode. |

## Verification

- `EXPLAIN (ANALYZE, BUFFERS)` clean for critical queries.
- No long-running/idle-in-transaction sessions; timeouts set.
- Autovacuum healthy; no wraparound risk.
- All FKs indexed; unused indexes dropped.
- Connection count under limit with headroom.
- Restore tested from backup.
- Roles least-privilege; RLS tested for cross-tenant access.
- Replication lag monitored and within bound.
- `pg_stat_statements` reviewed periodically.

## Common Mistakes

- `timestamp` instead of `timestamptz`; `float` for money.
- `serial` instead of identity columns.
- Missing FK indexes.
- `SELECT *` and `COUNT(*)` on huge tables per request.
- Long transactions / idle in transaction blocking vacuum.
- Unbounded connections; pool larger than the DB can serve.
- Migrations without `lock_timeout`; DDL during peak.
- `CREATE INDEX` without `CONCURRENTLY` on a live table.
- Overusing jsonb and losing constraints.
- No `statement_timeout`.
- Backups never restored.
- Superuser app role; `PUBLIC` schema abuse; `search_path` injection.
- Read replica used for read-your-writes.

## Security Considerations

- TLS for all connections (`sslmode=verify-full`), certificates managed.
- `pg_hba.conf` restricted by network, method (scram-sha-256), and role.
- Least-privilege roles; separate migration role with DDL rights.
- RLS for tenant isolation; test with a non-owner role.
- Encrypt backups and disks; apply retention/deletion for PII.
- Audit access (`log_connections`, `pgaudit` where required).
- Never put credentials in code or URLs that get logged.
- Protect against SQL injection upstream (parameterized queries).
- Patch versions - PostgreSQL security releases matter.

## Deliverables

- Schema with constraints and documented types.
- Index strategy with evidence.
- Connection and pool configuration.
- Role/privilege/RLS design.
- Backup/restore plan with tested recovery.
- Monitoring and maintenance runbook.

## Completion Criteria

- [ ] Constraints enforce the domain model.
- [ ] Indexes justified by plans; FKs indexed; unused dropped.
- [ ] Autovacuum healthy; no long transactions.
- [ ] Pooled connections under the limit with headroom.
- [ ] Timeouts (`statement_timeout`, `lock_timeout`, idle) configured.
- [ ] Backups tested with a restore drill; RPO/RTO documented.
- [ ] Least-privilege roles; RLS where multi-tenant.
- [ ] Monitoring covers statements, locks, lag, connections, wraparound.
- [ ] Critical queries have `EXPLAIN ANALYZE` evidence.
