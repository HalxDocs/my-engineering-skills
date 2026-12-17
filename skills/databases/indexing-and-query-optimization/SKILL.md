---
name: indexing-and-query-optimization
description: Make slow SQL fast with evidence - read EXPLAIN plans, design indexes, rewrite queries, and verify without guessing.
license: MIT
metadata:
  halx:
    category: databases
    version: 0.1.0
    maturity: reviewed
    tags: [database, indexing, query-optimization, explain, postgresql, performance, n-plus-one]
    last_reviewed: "2026-12-16"
    references:
      - https://www.postgresql.org/docs/current/using-explain.html
      - https://use-the-index-luke.com/
      - https://www.postgresql.org/docs/current/pgstatstatements.html
---

# Indexing and Query Optimization

## Mission and Scope

Diagnose and fix slow database queries using evidence: capture the query and its plan, read `EXPLAIN (ANALYZE, BUFFERS)` correctly, choose the right index or rewrite, and prove the improvement with measurements that hold under production data volumes.

Examples use PostgreSQL; the reasoning (selectivity, access paths, join strategies) transfers.

## When to Use

Use when:

- A page or endpoint is slow and the database is implicated.
- Adding indexes or reviewing an index-heavy schema.
- A query is fine in dev but slow in production (data volume, statistics).
- Planning a migration that will change query plans.
- Reviewing ORM-generated SQL.

When not to use:

- The slowness is in the application (serialization, N+1 at the app level, missing cache) - profile the app first.
- Lock contention is the issue (see `transactions-and-isolation`).
- The database is under-resourced - check CPU/IO/connections before tuning queries.

## Required Inputs

- The exact SQL (with parameters) and where it comes from.
- Realistic data volume and distribution (dev with 1000 rows proves nothing).
- PostgreSQL version and `EXPLAIN` output with `ANALYZE, BUFFERS`.
- Existing indexes and table statistics.
- The latency target.

## Workflow

### 1. Capture the slow query with real parameters

```sql
-- requires pg_stat_statements
SELECT query, calls, mean_exec_time, total_exec_time, rows
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

Normalize parameters, then reproduce with actual values. Check whether the parameter values change the plan (prepared statements with generic plans can be a trap - `plan_cache_mode`).

### 2. Measure the plan

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT ...;
```

`EXPLAIN ANALYZE` **executes** the query. On production, wrap writes in a transaction you roll back, or run on a replica with realistic data. Never run `ANALYZE` on a destructive statement without a guard.

### 3. Read the plan

Read inside-out from the most indented node. For each node ask:

| Signal | Meaning |
| --- | --- |
| `Seq Scan` on a big table with a selective filter | Missing/unusable index |
| `rows=1000` estimated vs `actual rows=100000` | Statistics wrong -> `ANALYZE`, extended stats |
| `Nested Loop` with `loops=100000` | Index lookup executed per outer row - check inner index |
| `Sort Method: external merge Disk: ...` | Sort spilled - increase `work_mem` or index the sort |
| `Hash Join ... Batches: N > 1` | Hash spilled to disk - memory |
| `Filter: ... Rows Removed by Filter: 999999` | Scan touching too many rows |
| High `shared read` buffers | I/O heavy - cache/index |
| `Index Only Scan` with high `Heap Fetches` | Visibility map not set - vacuum |
| `Bitmap Heap Scan` | Many matches; often fine, check recheck |

The comparison of estimated vs. actual rows is often the fastest path to the root cause: fix statistics before adding indexes.

### 4. Fix in order of likelihood

1. **Statistics**: `ANALYZE table;` or raise `default_statistics_target` for skewed columns; extended statistics for correlated columns (`CREATE STATISTICS ... (dependencies) ON a, b FROM t`).
2. **Index**: add the one the plan asks for (see below).
3. **Query rewrite**: remove functions on columns, avoid `OFFSET`, use `EXISTS`, split ORs, reduce columns, push limits.
4. **Schema**: normalize/denormalize, materialized view, partition.
5. **Configuration**: `work_mem` for sort-heavy queries (per-session, not globally huge), `random_page_cost` for SSD.
6. **App**: batch N+1, cache the result, paginate properly.

### 5. Design the index

Composite B-tree order: **equality columns -> range column -> sort columns**.

```sql
-- WHERE tenant_id = $1 AND status = $2 AND created_at > $3 ORDER BY created_at DESC
CREATE INDEX CONCURRENTLY idx_orders_tenant_status_created
  ON orders (tenant_id, status, created_at DESC);

-- covering (avoid heap fetch)
CREATE INDEX CONCURRENTLY idx_orders_covering
  ON orders (tenant_id, status, created_at DESC) INCLUDE (total);

-- partial (small, hot subset)
CREATE INDEX CONCURRENTLY idx_orders_pending
  ON orders (created_at) WHERE status = 'pending';

-- expression (query uses lower(email))
CREATE INDEX CONCURRENTLY idx_users_email_lower ON users (lower(email));
```

Specialized: GIN for `jsonb`/arrays/full-text (`to_tsvector`), BRIN for huge append-only time ranges, GiST for ranges/geo.

Checklist before adding: will the planner use it for this query? Is it selective enough? Does it duplicate an existing prefix? What does it cost on writes and storage?

### 6. Kill the classic anti-patterns

| Anti-pattern | Fix |
| --- | --- |
| `OFFSET 100000` | Keyset pagination (`WHERE (created_at, id) < ($1, $2)`) |
| `WHERE lower(email) = $1` (no expression index) | Expression index or normalize on write |
| Function/cast on the indexed column | Rewrite or expression index |
| `SELECT *` | Select needed columns (enables index-only scans) |
| N+1 from ORM loop | Batch load / join / `IN` with bounded sets |
| `COUNT(*)` on every list page | Approximate counts or cursor pagination without totals |
| `IN (huge list)` | Join against a temp table / `= ANY(array)` with bounds |
| `OR` across columns | `UNION ALL` of indexed branches, or a composite strategy |
| `LIKE '%term%'` | Trigram GIN (`pg_trgm`) or full-text search |
| Implicit cast disabling the index (`varchar` vs `int`) | Match types |
| Sort on a non-indexed column with LIMIT | Index matching the ORDER BY |
| Redundant indexes (same prefix) | Drop the redundant one |

### 7. Protect production while changing

- `CREATE INDEX CONCURRENTLY` (cannot run in a transaction; can fail leaving an INVALID index - drop and retry).
- `DROP INDEX CONCURRENTLY`.
- Set `lock_timeout`, `statement_timeout`.
- Test the migration on a production-like copy and measure the duration.
- Beware plan flips after schema changes - watch `pg_stat_statements` after deploying.

### 8. Verify

- Same query, same data, before/after plans and timings.
- p95 of the endpoint, not just one run.
- No regression for other queries (new index can change plans).
- Write throughput and storage impact measured.
- After deploy: monitor slow queries and plan changes.

## Decision Guide

| Question | Rule |
| --- | --- |
| Index or rewrite? | Fix statistics first; if the query shape is right, index; if it scans/joins badly, rewrite |
| How many indexes? | Each index must pay for itself in reads - measure `idx_scan` |
| Composite order? | Equality first, range next, sort last |
| Partial index? | When the query always filters on the same condition and the subset is small |
| JSONB search? | GIN with `jsonb_path_ops` for containment; promote frequently queried fields to columns |
| Partition? | For retention (drop partitions) or to keep indexes small, not as a first fix |
| Materialized view? | For expensive aggregates that tolerate staleness - with a refresh strategy |

## Verification

- `EXPLAIN (ANALYZE, BUFFERS)` shows the intended access path and acceptable time.
- Estimated vs. actual rows are close.
- No external sorts / hash batches for the hot query (or justified).
- Endpoint p95 improved under realistic load.
- New index used (`idx_scan` increases) and no other query regressed.
- Write cost acceptable (insert benchmark or storage delta).

## Common Mistakes

- **Optimizing on dev data** (tiny tables -> Seq Scan is optimal there).
- **Adding indexes without reading the plan.**
- **Ignoring estimated vs. actual row counts.**
- **`EXPLAIN ANALYZE` on production writes without a rollback guard.**
- **Not running `ANALYZE` after bulk changes.**
- **Index on every column** - write amplification and planner confusion.
- **Wrong composite order** - index unused.
- **Duplicate/redundant indexes.**
- **Casting or wrapping the indexed column.**
- **Assuming an index is used** - verify.
- **Tuning `work_mem` globally to 1 GB** - per-operation, can OOM under concurrency.
- **Fixing the query but not the N+1 that calls it 1000 times.**

## Security Considerations

- `EXPLAIN ANALYZE` on writes must be rolled back - a guard (`BEGIN; ... ROLLBACK;`) or a read replica.
- Plans and logs can contain parameter values (PII) - redact when sharing.
- Creating indexes requires elevated privileges - use a controlled migration role.
- `pg_stat_statements` stores normalized queries, but still treat it as sensitive.
- Query timeouts limit resource-exhaustion attacks; parameterization prevents injection (never concatenate).

## Deliverables

- Slow query captured with parameters and plan.
- Root cause (statistics, missing index, bad shape, N+1, config).
- Change (index/query/schema) with before/after plans and timings.
- Production-safe migration steps.
- Regression monitoring note.

## Completion Criteria

- [ ] Real query and realistic data volume reproduced.
- [ ] Plan read with estimated vs. actual analysis.
- [ ] Root cause stated with evidence.
- [ ] One change at a time, re-measured.
- [ ] Index justified, used, and non-redundant.
- [ ] Endpoint latency improved and verified.
- [ ] Migration safe (`CONCURRENTLY`, timeouts).
- [ ] No other query regressed; write cost checked.
