---
name: sql-engineering
description: Write correct, efficient SQL - NULL logic, joins, aggregation, window functions, pagination, portability, and injection safety.
license: MIT
metadata:
  halx:
    category: programming-languages
    subcategory: sql
    version: 0.1.0
    maturity: reviewed
    language: sql
    tags: [sql, database, queries, joins, window-functions, null-handling, performance, injection]
    last_reviewed: "2026-12-16"
    references:
      - https://www.postgresql.org/docs/current/queries.html
      - https://use-the-index-luke.com/
      - https://modern-sql.com/
---

# SQL Engineering

## Mission and Scope

Write SQL that returns the right rows for the right reason and performs at production scale: precise NULL handling, correct joins and aggregation, window functions, deterministic pagination, sargable predicates, and parameterization. Engine-specific tuning lives in the database skills.

## When to Use

Use when:

- Writing or reviewing queries for application code, reports, or migrations.
- A query returns wrong counts/duplicates or is slow.
- Writing analytics SQL with aggregation/windows.
- Porting SQL between engines.

When not to use:

- Schema design (database skills).
- Query planner internals (indexing skill covers the practical side).

## Required Inputs

- Engine and version (SQL dialects differ).
- Schema: tables, keys, indexes, nullability.
- Data volume and expected result size.
- Intended semantics: one row per what? (grain)

## Workflow

### 1. State the grain and the expected result

```text
"One row per order, with its latest payment status and total item count."
```

Most SQL bugs are grain bugs: fan-out from a join multiplies rows, and aggregates then lie.

### 2. Build incrementally

```sql
-- 1. base rows
SELECT id, customer_id, created_at FROM orders WHERE created_at >= $1;
-- 2. check counts at each step
-- 3. join, but verify the join key is unique on the "one" side
-- 4. aggregate only after the grain is right
```

Run intermediate queries and compare counts; do not write a 60-line query and debug it blind.

### 3. Handle NULL as the three-valued logic it is

```sql
-- NULL comparisons are UNKNOWN, which filters rows
SELECT * FROM users WHERE deleted_at IS NULL;      -- correct
SELECT * FROM users WHERE deleted_at <> now();     -- silently drops NULL rows

-- NOT IN with NULL poisons the whole predicate:
SELECT * FROM orders WHERE customer_id NOT IN (SELECT id FROM customers);
-- if any customers.id is NULL -> returns NO rows. Prefer:
SELECT * FROM orders o WHERE NOT EXISTS (
  SELECT 1 FROM customers c WHERE c.id = o.customer_id
);

-- aggregates ignore NULL:
-- COUNT(*) = rows, COUNT(col) = non-null values, AVG ignores NULL (may surprise)
-- COALESCE for defaults, but know whether 0 and "unknown" mean the same thing
```

Also: `NULL = NULL` is unknown; use `IS NOT DISTINCT FROM` (PostgreSQL) for null-safe equality.

### 4. Join deliberately

```sql
-- INNER: only matches        LEFT: keep left rows (NULL on right)
-- SEMI: EXISTS (no duplicate rows from the right side)
-- ANTI: NOT EXISTS
SELECT o.id, p.status
FROM orders o
LEFT JOIN payments p ON p.order_id = o.id;   -- fan-out if multiple payments per order!
-- if one payment per order: join on a deduplicated subquery, or aggregate
```

Rules: know whether the right side is unique per key; prefer `EXISTS` when you only need "does it exist"; avoid `SELECT *` across joins with ambiguous columns; join on indexed keys.

### 5. Aggregate correctly

```sql
SELECT customer_id, COUNT(*) AS orders, SUM(total_cents) AS revenue
FROM orders
WHERE status = 'paid'
GROUP BY customer_id
HAVING SUM(total_cents) > 100000;
```

Rules: every non-aggregated column in `GROUP BY`; filter rows with `WHERE` and groups with `HAVING`; aggregate after joins that preserve grain, or pre-aggregate in a subquery; `SUM` over a fan-out double counts - the most common report bug.

### 6. Use window functions for per-group logic

```sql
-- latest row per customer
SELECT * FROM (
  SELECT o.*, ROW_NUMBER() OVER (
    PARTITION BY customer_id ORDER BY created_at DESC, id DESC
  ) AS rn
  FROM orders o
) ranked
WHERE rn = 1;

-- running total
SELECT id, created_at,
       SUM(total_cents) OVER (PARTITION BY customer_id ORDER BY created_at, id) AS running
FROM orders;
```

`ROW_NUMBER` vs `RANK` vs `DENSE_RANK` differ on ties - choose on purpose. Window functions are evaluated after `WHERE`/`GROUP BY`; filter on the result with a subquery or `QUALIFY` where supported.

### 7. Page deterministically

```sql
-- keyset (index-friendly, stable)
SELECT id, created_at FROM orders
WHERE (created_at, id) < ($1, $2)
ORDER BY created_at DESC, id DESC
LIMIT 50;

-- offset (simple, but O(offset) and drifts on inserts)
SELECT ... ORDER BY created_at DESC, id DESC OFFSET 100000 LIMIT 50;
```

Always `ORDER BY` with a tiebreaker when using `LIMIT` - otherwise the result is arbitrary.

### 8. Keep predicates sargable

```sql
-- BAD: function on the column prevents index use
WHERE date_trunc('day', created_at) = '2026-12-16'
-- GOOD: range on the raw column
WHERE created_at >= '2026-12-16' AND created_at < '2026-12-17'

-- BAD: implicit cast
WHERE varchar_col = 123
-- BAD: leading wildcard
WHERE name LIKE '%smith%'   -- use trigram/full-text if needed
```

Avoid `OR` across different columns when an index per branch with `UNION ALL` is possible; avoid `!=` on low selectivity.

### 9. Prefer explicit, readable constructs

- `JOIN ... ON` over comma joins with `WHERE` (easier to read and harder to accidentally cross join).
- `CASE` over dialect-specific tricks.
- `UNION ALL` unless deduplication is intended (`UNION` sorts/dedupes - cost).
- CTEs for readability, but know your engine's materialization behaviour (PostgreSQL 12+ inlines by default; `MATERIALIZED` forces).
- Avoid `SELECT *` in production code (schema drift, extra I/O).

### 10. Verify semantics with tests

- Create fixture tables with known rows (including NULLs, duplicates, boundary dates).
- Assert exact result sets for each query.
- Test empty input and a row with NULL in every nullable column.
- Compare new and old query results during a rewrite (set difference both ways must be empty).

## Portability Notes

| Need | PostgreSQL | MySQL | SQL Server | SQLite |
| --- | --- | --- | --- | --- |
| Limit | `LIMIT` | `LIMIT` | `TOP`/`OFFSET FETCH` | `LIMIT` |
| Null-safe equal | `IS NOT DISTINCT FROM` | `<=>` | `IS NOT DISTINCT FROM` (2022) | `IS` |
| String concat | `||` | `CONCAT()` | `+` | `||` |
| Boolean | real `boolean` | `TINYINT(1)` | `BIT` | integer |
| Date truncation | `date_trunc` | `DATE_FORMAT` | `DATETRUNC`/`DATEADD` | `strftime` |
| UPSERT | `ON CONFLICT` | `ON DUPLICATE KEY` | `MERGE` | `ON CONFLICT` (3.24+) |

Test on the target engine; do not assume.

## Decision Guide

| Question | Rule |
| --- | --- |
| EXISTS or IN? | EXISTS for existence (NULL-safe, stops early); IN only with non-null, small lists. |
| JOIN or correlated subquery? | Measure; joins usually scale better, EXISTS can be better for semi-joins. |
| CTE or subquery? | CTE for readability; check materialization if performance matters. |
| UNION or UNION ALL? | ALL unless dedupe is required. |
| Window or self-join? | Window almost always clearer and faster. |
| Deduplicate? | `ROW_NUMBER` with an explicit tiebreaker, not `DISTINCT` on a subset. |

## Security Considerations

- Parameterize every value. Never concatenate user input into SQL - not even "safe" integers.
- Identifiers (table/column names) cannot be parameters: allowlist them.
- Least-privilege database roles for the application; separate migration role.
- Row-level security/tenant filters in every query touching tenant data; test cross-tenant.
- Views with `SECURITY DEFINER` (or equivalent) require a fixed `search_path` and careful review.
- Dynamic SQL built in stored procedures must use quoting functions (`quote_ident`, `quote_literal`) and allowlists.
- Do not log full SQL with parameters containing PII/secrets.
- `COPY`/file functions can read server files - restrict to superusers.

## Verification

- Grain confirmed (one row per expected entity) on realistic data.
- NULL cases tested explicitly.
- Fan-out checked by count comparison.
- `ORDER BY` deterministic with `LIMIT`.
- `EXPLAIN` reviewed for production-size queries.
- Result set tested against fixtures.
- Rewrites compared with symmetric set difference.
- No dynamic SQL from input; parameters used.

## Common Mistakes

- `NOT IN` with NULL.
- Aggregating after a fan-out join (double counting).
- Missing `GROUP BY` columns (or relying on MySQL's permissive mode).
- `LIMIT` without `ORDER BY`.
- Offset pagination on large tables.
- Function/cast on an indexed column.
- `SELECT *` in production.
- Integer division surprises.
- Timezone-naive timestamp comparisons; `BETWEEN` on timestamps including the end boundary.
- `UNION` where `UNION ALL` was meant.
- Correlated subquery in `SELECT` executed per row.
- Comparing `NULL = NULL`.
- "It worked on my 100 rows".

## Deliverables

- Queries with stated grain and documented assumptions.
- Tests with fixtures covering NULL, empty, duplicates, boundaries.
- `EXPLAIN` evidence for production queries.
- Portability notes for the target engine.

## Completion Criteria

- [ ] Grain stated and verified.
- [ ] NULL semantics tested.
- [ ] Joins correct (no accidental fan-out).
- [ ] Aggregation and grouping correct.
- [ ] Deterministic ordering/pagination.
- [ ] Sargable predicates and reviewed plan.
- [ ] Parameterized and least privilege.
- [ ] Fixture-based tests pass.
- [ ] Target-engine dialect verified.
