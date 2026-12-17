---
name: mysql-operations
description: Operate MySQL/InnoDB well - sql_mode, utf8mb4, index prefixes, gap locks, online DDL, replication, backups, and grants.
license: MIT
metadata:
  halx:
    category: databases
    subcategory: mysql
    version: 0.1.0
    maturity: reviewed
    language: null
    tags: [mysql, innodb, database, replication, backups, indexes, ddl, security]
    last_reviewed: "2026-12-17"
    references:
      - https://dev.mysql.com/doc/refman/8.4/en/
      - https://dev.mysql.com/doc/refman/8.4/en/innodb-locking.html
---

# MySQL Operations

## Mission and Scope

Run MySQL (8.x, InnoDB) correctly: strict SQL mode, proper character sets and types, index-aware queries, lock understanding, safe schema changes, replication and tested backups, and least-privilege accounts.

Query tuning details are in `indexing-and-query-optimization`; isolation semantics in `transactions-and-isolation`.

## When to Use

Use when:

- Designing or reviewing a MySQL schema or migration.
- Debugging locks, deadlocks, replication lag, or connection exhaustion.
- Setting up users, backups, or replicas.
- Choosing between MySQL variants (PostgreSQL may be the better default - decide deliberately).

When not to use:

- MariaDB-specific behaviour (similar, not identical).
- Non-relational engines.

## Required Inputs

- Version and edition (MySQL 8.0/8.4 LTS, Percona, Aurora MySQL, MariaDB).
- Workload (OLTP), read/write ratio, concurrency.
- Managed or self-hosted; backup capability.
- Tenancy and data classification.

## Workflow

### 1. Configure sane defaults

```ini
[mysqld]
sql_mode = STRICT_ALL_TABLES,ONLY_FULL_GROUP_BY,NO_ZERO_DATE,NO_ENGINE_SUBSTITUTION
character-set-server = utf8mb4
collation-server = utf8mb4_0900_ai_ci
innodb_flush_log_at_trx_commit = 1
sync_binlog = 1
max_connections = 500          # size to actual pool needs; connections are expensive
wait_timeout = 600
innodb_buffer_pool_size = <50-75% of RAM on a dedicated DB host>
slow_query_log = ON
long_query_time = 0.5
binlog_expire_logs_seconds = 604800
```

Strict mode is non-negotiable: without it, truncated strings and invalid dates become silent data corruption.

### 2. Schema conventions

- `utf8mb4` everywhere (emoji and full Unicode; `utf8` in MySQL is not UTF-8).
- Integer `BIGINT UNSIGNED AUTO_INCREMENT` PKs (InnoDB clusters by PK; keep it small and monotonic), or UUID binary(16) if distributed generation is needed.
- `DATETIME(6)` in UTC vs `TIMESTAMP` (range-limited, timezone-converted) - pick one convention and document it.
- `DECIMAL` for money; never `FLOAT`.
- `JSON` only for dynamic attributes; generated columns + indexes for queried fields.
- `NOT NULL` with defaults by default; FKs enforced (`foreign_key_checks` understood in migrations).
- Explicit `utf8mb4` collation on columns that join/sort.

### 3. Indexes

- Leftmost-prefix rule for composite indexes; equality columns first, then range, then sort.
- Every FK child column needs an index (InnoDB requires one on the parent; the child side matters for deletes/joins).
- Covering indexes for hot queries; avoid redundant prefixes.
- Use `EXPLAIN ANALYZE` (8.0.18+) and `performance_schema` to verify use.
- Index cardinality matters: low-selectivity leading columns waste the index.

### 4. Understand locks

- InnoDB row locks plus **gap locks** under `REPEATABLE READ` (the default) - range queries can lock gaps and block inserts.
- `FOR UPDATE` vs `FOR SHARE`; lock ordering to avoid deadlocks.
- `SHOW ENGINE INNODB STATUS` for the latest deadlock; retry on `1213` (deadlock) and `1205` (lock wait timeout).
- Keep transactions short; no network calls inside.
- Consider `READ COMMITTED` for high-contention workloads (fewer gap locks) - understand the isolation trade-off.

### 5. Safe schema changes

- Prefer online DDL (`ALGORITHM=INSTANT` for supported operations such as adding a column at the end of a table, `INPLACE` otherwise). Even "online" DDL takes a brief metadata lock: set `lock_wait_timeout` and run during low traffic.
- For large tables, use `gh-ost`/`pt-online-schema-change` with replication monitoring.
- Expand/contract for app compatibility; never rename in one step.
- Back up before destructive changes; test on a production-size copy.

### 6. Connections and pooling

- App pools (e.g. HikariCP) small (10-20 per pod), total below `max_connections` minus admin reserves.
- Watch `Threads_connected`, `Threads_running`, `Aborted_connects`.
- ProxySQL/MySQL Router for pooling/routing if needed.
- Kill long idle sessions; set timeouts.

### 7. Replication and HA

- Binlog enabled with GTID; replicas for reads/HA; monitor `Seconds_Behind_Source` (can lie under long transactions - also check heartbeat lag).
- Failover tooling (managed, Orchestrator, MHA) with fencing/split-brain prevention.
- Read replicas may be stale: route read-your-writes to the primary.
- Semi-synchronous replication reduces loss windows; understand the latency cost.

### 8. Backups

- Physical (XtraBackup/Enterprise Backup) for large DBs; logical (`mysqldump --single-transaction`) for portability.
- Binlog archiving for point-in-time recovery.
- Encrypt backups, store offsite, and **test restores**.
- Document RPO/RTO.

### 9. Monitoring

Slow query log + `performance_schema` (top digests), `SHOW ENGINE INNODB STATUS`, buffer pool hit rate, replication lag, connections, disk space, temp tables on disk, deadlocks/sec.

### 10. Access control

```sql
CREATE USER 'app'@'10.0.%' IDENTIFIED BY '<from secret manager>';
GRANT SELECT, INSERT, UPDATE, DELETE ON app.* TO 'app'@'10.0.%';
-- separate migration user with DDL rights
-- no app access to mysql.*; no SUPER; no FILE
REVOKE ALL PRIVILEGES, GRANT OPTION FROM 'app'@'10.0.%';
```

Bind to a private address, require TLS (`REQUIRE SSL`), no `root` from remote.

## Decision Guide

| Question | Rule |
| --- | --- |
| MySQL or PostgreSQL? | Default to PostgreSQL unless MySQL is already the platform, a managed service requires it, or the team's expertise is MySQL. |
| `DATETIME` or `TIMESTAMP`? | `DATETIME(6)` in UTC (no implicit conversion) with an explicit convention; `TIMESTAMP` only when you want automatic conversion. |
| Isolation? | `REPEATABLE READ` default; consider `READ COMMITTED` under high contention; use `SERIALIZABLE` sparingly. |
| Online DDL or gh-ost? | Native online DDL for supported small changes; gh-ost for large tables and long locks. |
| UUID PK? | Prefer monotonic IDs; if UUID, use binary(16) and consider ordered UUIDs (UUIDv7). |

## Verification

- `sql_mode` strict and `utf8mb4` verified (`SELECT @@sql_mode, @@character_set_server`).
- `EXPLAIN ANALYZE` shows index use for critical queries.
- Deadlock rate monitored; retries implemented.
- DDL executed with lock timeout on a replica-like copy first.
- Replication lag monitored and failover tested.
- Restore from backup verified.
- Users least-privilege; remote root disabled; TLS required.
- Slow query log reviewed.

## Common Mistakes

- Non-strict `sql_mode` (silent truncation).
- `utf8` instead of `utf8mb4`.
- `TIMESTAMP` surprises across time zones; `0000-00-00` dates.
- Missing FK indexes.
- Long transactions + gap locks -> deadlock storms.
- `ALTER TABLE` on huge tables without online tools.
- Unbounded connections.
- `SELECT *`, OFFSET pagination.
- Read replica for read-your-writes.
- Backups never restored.
- `root` used by apps.
- Floats for money.
- `ONLY_FULL_GROUP_BY` disabled to make a query pass.

## Security Considerations

Least-privilege users per service, TLS, private binding, and a firewall. Protect `mysql.user`, avoid `FILE`/`SUPER` grants, and audit logins. Encrypt backups (they contain everything). Parameterized queries prevent injection. `LOAD DATA LOCAL` can be an exfiltration vector - disable where not needed. Keep MySQL patched (security releases matter). Secrets from a manager, never in `my.cnf` committed to git.

## Deliverables

- Schema conventions and migration process.
- Index strategy with plan evidence.
- Connection/pool configuration.
- Replication and failover design.
- Tested backup/restore.
- Monitoring and grants.

## Completion Criteria

- [ ] Strict mode, utf8mb4, sane types and constraints.
- [ ] FK indexes and verified query plans.
- [ ] Lock/deadlock handling with retries.
- [ ] Online DDL process with lock timeouts.
- [ ] Pools sized and connections monitored.
- [ ] Replication lag monitored; failover tested.
- [ ] Backups restored successfully.
- [ ] Least-privilege accounts, TLS, private binding.
- [ ] Monitoring for slow queries, replication, disk.
