# Database Standard

## Schema

- Names: `snake_case`, plural tables, singular columns, explicit FKs (`orders.customer_id`), consistent index prefixes (`idx_<table>_<columns>`).
- Primary keys: `bigint GENERATED ALWAYS AS IDENTITY` unless distributed generation requires UUIDv7/ULID.
- `NOT NULL` by default; `timestamptz` for time (UTC); `numeric` or integer minor units for money; no floats for money.
- Constraints encode the domain: `CHECK`, `UNIQUE`, `FOREIGN KEY` with an explicit `ON DELETE` policy.
- `jsonb` only for genuinely dynamic attributes - anything queried/constrained gets a column.
- Every FK column has an index.

## Queries

- No `SELECT *` in application code.
- Bounded result sets; keyset pagination instead of OFFSET for large tables.
- Parameterized statements only; identifiers from allowlists.
- `EXPLAIN (ANALYZE, BUFFERS)` evidence for any new query on a large table.
- Statement timeout per role/transaction; no unbounded queries from user input.

## Migrations

- Versioned, forward-only (or with tested down migrations), committed, reviewed.
- `lock_timeout` set (e.g. 3 s) and retried; never run DDL during peak without a plan.
- `CREATE INDEX CONCURRENTLY` for live tables; `ADD COLUMN` with non-volatile defaults; validate constraints without long locks (expand/contract).
- Expand/migrate/contract for zero-downtime changes; app compatible with both schemas during rollout.
- Destructive migrations require a verified backup and a data-owner sign-off.

## Access and Security

- One least-privilege role per service; separate migration role; no superuser from app code.
- TLS to the database; credentials from a secret manager.
- Row-level security for multi-tenant tables as defense in depth; application authorization always.
- Production access is break-glass, audited, and read-only by default.
- PII classified, encrypted, retained and deleted per policy; backups protected.

## Operations

- Connection pools sized to the database's capacity (not the default), monitored.
- Backups: automated, encrypted, and **restore-tested** quarterly; RPO/RTO documented.
- Autovacuum healthy; no long idle transactions; wraparound monitored.
- Replication lag monitored and bounded; read-your-writes routed to the primary.
- `pg_stat_statements` (or engine equivalent) reviewed; slow query log with a threshold.

## Change Checklist

- [ ] Migration has lock analysis and rollback/forward-fix plan
- [ ] Index justified by a plan; unused indexes dropped
- [ ] Constraints and types correct
- [ ] Backup exists before destructive change
- [ ] App and old app version both work during rollout
- [ ] Access uses least-privilege role
