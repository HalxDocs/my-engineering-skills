---
name: go-database
description: Access databases safely from Go - pooling, context, transactions, retries, migrations, testing, and SQL pitfalls.
license: MIT
metadata:
  halx:
    category: programming-languages
    subcategory: go
    version: 0.1.0
    maturity: reviewed
    language: go
    tags: [go, database, sql, postgres, transactions, connection-pool, migrations]
    last_reviewed: "2026-12-16"
    references:
      - https://pkg.go.dev/database/sql
      - https://github.com/jackc/pgx
      - https://go.dev/doc/database/
---

# Go Database Access

## Mission and Scope

Use `database/sql` (or a driver-specific client such as `pgx`) correctly: bounded connection pools, context-aware queries, short and retried transactions, explicit NULL handling, versioned migrations, and tests against the real engine.

Covers application data access in Go. Database-specific design (indexing, isolation, replication) lives in the database skills; this is the Go-side discipline.

## When to Use

Use when:

- Adding database access to a Go service.
- Reviewing SQL code in Go.
- Debugging pool exhaustion, "context deadline exceeded", deadlocks, or connection storms.
- Choosing between `database/sql`, `pgx`, and an ORM.
- Writing migrations or integration tests.

When not to use:

- The question is about schema design or query plans - see the PostgreSQL/MySQL skills.
- You need distributed transaction patterns across services - see distributed systems skills.

## Required Inputs

- Database engine and version, and its connection limit.
- Driver (`pgx`, `lib/pq`, `mysql`, `sqlite3`, ...) and placeholder syntax (`$1` vs `?`).
- Traffic profile and latency budget.
- Transaction/isolation requirements per operation.
- Migration tooling already in use.

## Workflow

### 1. Choose the access layer

| Option | Use when | Trade-offs |
| --- | --- | --- |
| `database/sql` + driver | Portable, simple queries | Generic API; less engine-specific power |
| `pgx` (`pgxpool`) | PostgreSQL, performance, COPY, LISTEN/NOTIFY, typed protocol | Postgres-specific |
| Query builder (squirrel, sqlc) | Dynamic filters or generated type-safe queries | sqlc: generated from SQL, excellent; builders can obscure SQL |
| ORM (GORM, ent, ...) | CRUD-heavy domains, fast start | Hidden SQL, N+1, escape hatches needed; never let it hide transactions or locking |

Rule: know the SQL being executed. If you cannot print the query, you cannot debug it.

### 2. Configure the pool with arithmetic, not defaults

```go
// Database allows 100 connections total; 3 service replicas share it.
// Reserve headroom for migrations, admin, and other services: 100 / (3 + 2) ~= 20 per replica.
db.SetMaxOpenConns(20)
db.SetMaxIdleConns(20)
db.SetConnMaxLifetime(30 * time.Minute) // must be < server/proxy idle timeout
db.SetConnMaxIdleTime(5 * time.Minute)
```

Rules:

- `MaxOpenConns` must respect the database limit divided by replica count plus headroom. Unlimited is a classic outage.
- `MaxIdleConns` ≈ `MaxOpenConns` for steady traffic; otherwise connections are constantly reopened.
- `ConnMaxLifetime` shorter than load balancer / server idle timeout (often 5-30 min) to avoid using half-closed connections.
- Monitor `db.Stats()`: `WaitCount`, `WaitDuration`, `InUse`, `Idle`, `OpenConnections`.

### 3. Always pass context with a timeout

```go
ctx, cancel := context.WithTimeout(r.Context(), 2*time.Second)
defer cancel()
row := db.QueryRowContext(ctx, `SELECT ... WHERE id = $1`, id)
```

Never `context.Background()` in a request path. Never a database call without a timeout - a hung query exhausts the pool and takes the service down with it.

### 4. Write queries explicitly

```go
rows, err := db.QueryContext(ctx, `SELECT id, email FROM users WHERE tenant_id = $1 ORDER BY id LIMIT 100`, tenantID)
if err != nil {
    return fmt.Errorf("list users: %w", err)
}
defer rows.Close()
for rows.Next() {
    var u User
    if err := rows.Scan(&u.ID, &u.Email); err != nil {
        return fmt.Errorf("scan user: %w", err)
    }
    out = append(out, u)
}
if err := rows.Err(); err != nil { // always check: network errors surface here
    return fmt.Errorf("iterate users: %w", err)
}
```

Rules:

- List columns explicitly; `SELECT *` breaks on schema changes and wastes I/O.
- `defer rows.Close()` and check `rows.Err()`.
- NULLs: use `sql.NullString`/`sql.NullTime`/pointers, or `COALESCE` in SQL. Scanning NULL into a plain string fails.
- Placeholders only - never concatenate values. Identifiers cannot be parameters: validate against an allowlist if dynamic.
- Money: integer minor units or `decimal`; never `float64`.
- Time: store UTC, `timestamptz` in Postgres, handle timezone at the edges.

### 5. Transactions: short, explicit, retryable

Verified helper (compiles as a standard-library-only package; see the repository validation):

```go
package store

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"time"
)

// WithTx runs fn inside a transaction, rolling back on error or panic.
func WithTx(ctx context.Context, db *sql.DB, opts *sql.TxOptions, fn func(context.Context, *sql.Tx) error) error {
	tx, err := db.BeginTx(ctx, opts)
	if err != nil {
		return fmt.Errorf("begin transaction: %w", err)
	}
	defer func() {
		if p := recover(); p != nil {
			_ = tx.Rollback()
			panic(p)
		}
	}()
	if err := fn(ctx, tx); err != nil {
		_ = tx.Rollback()
		return err
	}
	if err := tx.Commit(); err != nil {
		return fmt.Errorf("commit transaction: %w", err)
	}
	return nil
}

// ConfigurePool sizes the pool from the database's connection limit.
func ConfigurePool(db *sql.DB, maxConns int, idleTimeout time.Duration) {
	db.SetMaxOpenConns(maxConns)            // never exceed the database limit
	db.SetMaxIdleConns(maxConns)            // avoid churn under steady load
	db.SetConnMaxLifetime(30 * time.Minute) // rotate credentials / DNS changes
	db.SetConnMaxIdleTime(idleTimeout)      // match the server's idle timeout
}

// ScanRow shows explicit NULL handling: the column may be absent.
func ScanRow(ctx context.Context, db *sql.DB, id int64) (string, error) {
	var name sql.NullString
	err := db.QueryRowContext(ctx, `SELECT name FROM widgets WHERE id = $1`, id).Scan(&name)
	if errors.Is(err, sql.ErrNoRows) {
		return "", fmt.Errorf("widget %d: not found", id)
	}
	if err != nil {
		return "", fmt.Errorf("query widget %d: %w", id, err)
	}
	if !name.Valid {
		return "", nil
	}
	return name.String, nil
}
```

Transaction rules:

- Choose isolation deliberately (`sql.LevelReadCommitted` is the Postgres default; `Serializable` for invariants spanning rows).
- Keep transactions short: no HTTP calls, no user input waits, no large loops inside.
- Lock only what you must (`SELECT ... FOR UPDATE` on the specific rows), and acquire locks in a consistent order to avoid deadlocks.
- Retry serialization failures (`40001`), deadlocks (`40P01`), and connection errors - only for idempotent transactions, with bounded exponential backoff + jitter.
- Do not retry constraint violations or application errors.

```go
func withRetry(ctx context.Context, attempts int, fn func(context.Context) error) error {
	var err error
	for i := 0; i < attempts; i++ {
		if err = fn(ctx); err == nil {
			return nil
		}
		if !isRetryable(err) {
			return err
		}
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(time.Duration(1<<i)*50*time.Millisecond + jitter()):
		}
	}
	return fmt.Errorf("after %d attempts: %w", attempts, err)
}
```

### 6. Migrations

- Versioned, forward-only files under source control (golang-migrate, goose, atlas, Flyway).
- Run as a deploy step or init job - not from every app replica at startup (races).
- Expand/contract for zero-downtime: add nullable column -> backfill in batches -> dual write/read -> switch -> drop old.
- Test migrations against a production-like snapshot; measure lock time on large tables.
- Every migration needs a rollback story (down migration or forward fix), and backups before destructive ones.

### 7. Test against the real engine

```go
// integration test, skipped with -short
db, cleanup := startPostgres(t) // container or CI service
t.Cleanup(cleanup)
migrate(t, db)
// per-test isolation: unique schema, or transaction rollback
```

- Use the same engine and version as production; SQLite will not catch Postgres locking or type differences.
- Run the real migrations.
- Test the failure paths: duplicate key, serialization retry, context cancellation, NULL columns.
- Race-enable tests that share the pool.

### 8. Observe the database layer

- Metrics: query duration histogram by query name, pool stats, errors by SQLSTATE class.
- Log slow queries with parameters redacted.
- Traces: span per query with `db.system`, statement name (not raw SQL with values).
- Alerts on pool wait time, not only error rate.

## Decision Guide

| Situation | Choice |
| --- | --- |
| Read-your-writes required | Same connection/primary for the read, or return the written value |
| Reporting queries | Read replica, long timeout, separate pool |
| Bulk insert | `COPY` (pgx) or multi-row insert in one transaction |
| Hot row contention | Shorten transaction, advisory lock, queue the increments |
| Dynamic filters | Query builder with parameters, or multiple static queries |
| ORM domain logic | ORM for CRUD, explicit SQL for hot/locking queries |
| Background job touches DB | Separate pool with lower limit; job-level timeout |
| Pool exhausted | Find long queries/leaks first; raising the limit is not a fix |

## Verification

- `go vet`, `go test -race` pass; integration tests run against the real engine.
- Pool limits justified by arithmetic and monitored (`db.Stats()`).
- Every query has a context with deadline.
- `rows.Close` + `rows.Err()` checked.
- Transactions have isolation choice, no network calls inside, and retry policy.
- Migration runs from zero and from a snapshot, and rolls forward cleanly.
- `EXPLAIN (ANALYZE, BUFFERS)` checked for the critical queries.
- No `SELECT *`, no string-concatenated values, no `float64` money.

## Common Mistakes

- **Unlimited pool** or pool larger than the database can serve.
- **Missing context timeout**, so a slow query blocks everything.
- **Forgetting `rows.Close`** (connection leak) or `rows.Err()` (silent partial results).
- **Long transactions** holding locks across network calls.
- **N+1 queries** from an ORM loop.
- **`sql.ErrNoRows` treated as a generic error** (500 instead of 404).
- **Scanning NULL into a non-nullable type**.
- **Ignoring SQLSTATE**: retrying constraint violations forever.
- **Migrations at startup** from every replica.
- **Test database different from production** engine/version.
- **`SELECT *` + positional Scan** breaking on schema change.
- **Time zones**: storing local time, comparing `timestamp` with `timestamptz`.
- **Off-by-default read replicas** causing stale reads after writes.

## Security Considerations

- Parameterized queries only; dynamic identifiers from an allowlist.
- Least-privilege database users per service (no superuser, no DDL in the app user).
- TLS to the database; secrets from a secret manager, never in code or logs.
- Tenant isolation enforced in the query (`WHERE tenant_id = $1`) or row-level security - test it explicitly.
- Encrypt backups and understand retention/deletion obligations for PII.
- Do not log SQL parameters that may contain tokens or personal data.
- Apply statement timeouts at the database level too (`statement_timeout`), so an abandoned query dies.
- Audit access to sensitive tables.

## Deliverables

- Data access layer with configured pool and context timeouts.
- Explicit queries with NULL/error handling.
- Transaction helpers with isolation and retry policy.
- Versioned migrations with rollout plan.
- Integration tests against the real engine.
- Metrics/tracing for queries and pool.

## Completion Criteria

- [ ] Pool sized by arithmetic and monitored.
- [ ] All queries context-bound with deadlines.
- [ ] Rows closed and `Err()` checked; NULLs handled.
- [ ] Transactions short, isolation explicit, retries classified.
- [ ] Migrations versioned, tested, zero-downtime plan.
- [ ] Integration tests on the production engine/version.
- [ ] No injection surface, no secrets in logs, least-privilege user.
- [ ] Critical queries checked with the query planner.
