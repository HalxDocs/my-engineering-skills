---
name: transactions-and-isolation
description: Reason about ACID and isolation - MVCC snapshots, anomaly tables, locking, deadlocks, serialization retries, and optimistic concurrency.
license: MIT
metadata:
  halx:
    category: databases
    version: 0.1.0
    maturity: reviewed
    tags: [database, transactions, isolation-levels, mvcc, locking, deadlocks, serializable, concurrency]
    last_reviewed: "2026-12-16"
    references:
      - https://www.postgresql.org/docs/current/transaction-iso.html
      - https://www.postgresql.org/docs/current/explicit-locking.html
      - https://jepsen.io/consistency
---

# Transactions and Isolation

## Mission and Scope

Choose and use transaction isolation deliberately: know which anomalies each level permits, when to lock, how to retry serialization failures, and how to test concurrent correctness. Applies primarily to relational databases (examples in PostgreSQL), with portable concepts.

## When to Use

Use when:

- Two requests can touch the same rows concurrently (balances, inventory, counters, seat booking).
- Choosing an isolation level or a locking strategy.
- A test passes alone but fails in parallel, or production loses updates.
- A deadlock or "could not serialize access" appears.
- Migrating to/from an ORM that hides transactions.

When not to use:

- Single-writer, sequential workloads.
- Read-only analytics where snapshot consistency is enough (still know the level).

## Required Inputs

- The invariant (balance >= 0, one booking per seat).
- Concurrency profile (contending rows, transaction duration).
- Engine and version (PostgreSQL, MySQL/InnoDB, SQLite differ).
- Retry policy and idempotency of the transaction.

## ACID, Precisely

- **Atomicity**: all or nothing (rollback on error).
- **Consistency**: constraints and invariants hold at commit (your job to encode them).
- **Isolation**: concurrent transactions do not observe forbidden intermediate states (level-dependent).
- **Durability**: committed data survives crashes (`fsync=on`; know your replica fsync).

Isolation is the subtle one: "ACID-compliant" says nothing about which anomalies are prevented.

## Anomalies

| Anomaly | Description |
| --- | --- |
| Dirty read | Read uncommitted data from another transaction |
| Non-repeatable read | Same row read twice, different value |
| Phantom read | Same query twice, new rows appear |
| Read skew | Two reads in one transaction see inconsistent snapshots |
| Lost update | Two read-modify-write cycles, one overwrites the other |
| Write skew | Two transactions each read a set, each writes part, invariant broken |
| Serialization anomaly | Any result impossible under some serial order |

## Isolation Levels (SQL Standard vs PostgreSQL)

| Level | Dirty read | Non-repeatable | Phantom | Lost update | Write skew |
| --- | --- | --- | --- | --- | --- |
| Read Uncommitted | allowed (PG: not possible) | allowed | allowed | allowed | allowed |
| Read Committed (PG default) | not possible | possible | possible | possible | possible |
| Repeatable Read | not possible | not possible | allowed by standard; **PG prevents** | not possible* | possible |
| Serializable | not possible | not possible | not possible | not possible | not possible |

*PostgreSQL's Repeatable Read aborts a transaction that tries to update a row changed by a concurrent committed transaction (`40001`), rather than losing the update.

Key facts:

- **Read Committed**: each *statement* sees a fresh snapshot. Two statements in one transaction can see different data (read skew). A read-modify-write across statements is vulnerable to lost updates unless you lock or use a conditional update.
- **Repeatable Read**: one snapshot for the *whole transaction*. Good for multi-statement reads and for "read a consistent picture". Writes that conflict with a concurrent commit abort with a serialization failure.
- **Serializable** (PostgreSQL SSI): detects dangerous structures and aborts one transaction (`40001`). You must retry. It costs tracking overhead and more aborts under contention.
- MySQL/InnoDB defaults to Repeatable Read, with different lock semantics (gap locks for some operations), and can allow different anomalies - know your engine.

## Locking Primer (PostgreSQL)

| Lock | Blocks | Use |
| --- | --- | --- |
| `FOR UPDATE` | Other `FOR UPDATE`, `FOR NO KEY UPDATE`, updates, deletes | Read-modify-write of the row |
| `FOR NO KEY UPDATE` | Updates of the same row; does not block FK checks | Updating non-key columns |
| `FOR SHARE` | Writers | Read and prevent change |
| `FOR KEY SHARE` | Key updates / deletes | FK validation (implicit) |

Rules:

- Lock rows in a consistent order (e.g. by sorted ID) to avoid deadlocks.
- `FOR UPDATE` on a row that does not exist locks nothing - a concurrent insert can still create it (no gap locks in PostgreSQL). Use a unique constraint or a parent-row lock.
- Locks are held until commit: keep transactions short, no network calls inside.
- `LOCK TABLE`/DDL takes strong locks - see the PostgreSQL skill for `lock_timeout`.

## Workflow

### 1. State the invariant

```text
- account.balance >= 0
- at most one active booking per seat
- exactly one open invoice per order
```

### 2. Identify the races

For each invariant: which transactions read/write which rows? Can two interleave to break it? Draw the interleaving.

### 3. Choose the mechanism

| Situation | Mechanism |
| --- | --- |
| Simple counter / balance | Atomic `UPDATE ... SET x = x - $1 WHERE x >= $1` (no read-modify-write) |
| Read then decide based on the row | `SELECT ... FOR UPDATE` inside a short transaction |
| Insert uniqueness | `UNIQUE` constraint + `ON CONFLICT` handling |
| Invariant across multiple rows (write skew) | `SERIALIZABLE` + retry, or materialize the conflict (lock a parent row) |
| Optimistic UI / low contention | Version column: `UPDATE ... WHERE version = $n` and check rows affected |
| Cross-process mutual exclusion | Advisory lock (`pg_advisory_xact_lock`) with a consistent key |
| Queue claiming | `SELECT ... FOR UPDATE SKIP LOCKED` |

### 4. Write the conditional update (no read-modify-write)

```sql
-- transfer, atomically enforcing the balance invariant
BEGIN;
UPDATE accounts SET balance = balance - 100 WHERE id = 1 AND balance >= 100;
-- check rows affected = 1, else rollback with "insufficient funds"
UPDATE accounts SET balance = balance + 100 WHERE id = 2;
INSERT INTO ledger (from_id, to_id, amount) VALUES (1, 2, 100);
COMMIT;
```

Deadlock-safe: lock accounts in a deterministic order (e.g. `UPDATE ... ORDER BY id` via a CTE or sort the two IDs in the app).

### 5. Write the optimistic version check

```sql
UPDATE documents
SET body = $2, version = version + 1
WHERE id = $1 AND version = $3;
-- rows affected = 0 -> someone else changed it: reload, merge, retry
```

### 6. Retry serialization failures

```go
for attempt := 0; attempt < 3; attempt++ {
    err := runTx(ctx, db, func(tx *sql.Tx) error { ... })
    if err == nil {
        return nil
    }
    var pgErr *pgconn.PgError // or check by SQLSTATE string
    if errors.As(err, &pgErr) && pgErr.Code == "40001" {
        continue // retry the whole transaction
    }
    return err
}
```

Retry only `40001` (serialization) and `40P01` (deadlock), with backoff + jitter. The transaction function must be safe to re-run (no external side effects inside; use an outbox).

### 7. Keep transactions short

- No HTTP calls, user waits, file uploads, or email inside a transaction.
- Set `statement_timeout` and `idle_in_transaction_session_timeout`.
- Publish side effects after commit (outbox).

### 8. Test concurrency

- Two connections in a test, interleaved with barriers (not `sleep`).
- Repeat under `-race` if Go, and run N times.
- Property: run K concurrent transfers, assert the sum of balances is constant and none is negative.
- Verify the anomaly you feared is impossible: e.g. for write skew, two doctors removing themselves must leave at least 2.

## Decision Guide

| Question | Rule |
| --- | --- |
| Default level? | Read Committed is fine if you lock or use conditional updates for races. |
| Multi-statement snapshot? | Repeatable Read. |
| Complex invariant across rows? | Serializable + retry (simplest to reason about), or explicit locking. |
| Read-modify-write? | Conditional update or `FOR UPDATE` - never plain SELECT then UPDATE. |
| Hot counter? | Atomic increment; batch if needed. |
| Lock wait too long? | Shorten the transaction, lock fewer rows, retry with backoff. |
| Cross-service transaction? | Saga/outbox - see distributed-transactions-and-sagas. |

## Verification

- Invariant encoded as constraint or explicitly tested under concurrency.
- Interleaving tests (two sessions) reproduce the anomaly before the fix and not after.
- Serialization failures retried, with a metric for retries.
- No long transactions or network calls inside them.
- Deadlock ordering respected; deadlock rate monitored.
- Row-affected checks after every conditional update.
- Isolation level explicit (not silently relying on the engine default).

## Common Mistakes

- **SELECT then UPDATE** without a lock - lost update.
- **Assuming Repeatable Read prevents write skew** - it does not (use Serializable or locks).
- **Not retrying serialization failures** - errors under load.
- **Retrying non-transactional side effects** (charging twice) - outbox.
- **Long transactions** - bloat, locks, vacuum starvation.
- **Idle in transaction** - connections held, vacuum blocked.
- **Locking rows in inconsistent order** - deadlocks.
- **`FOR UPDATE` on a missing row** and assuming insertion is blocked.
- **Holding an advisory lock across a network call** in session mode.
- **Testing only sequentially.**
- **Relying on the ORM's implicit transaction boundaries** without knowing them.
- **Ignoring the rows-affected result.**

## Security Considerations

- Parameterized statements only; transactions do not prevent injection.
- Authorization checks must happen inside or before the transaction and consider the current state (not a stale read).
- Long-held locks can be a DoS - set `lock_timeout`/`statement_timeout`, and ensure one client cannot block others indefinitely.
- Serializable retries must not re-run side effects (emails, charges) - idempotency.
- Do not log SQL parameters that may contain PII/secrets.
- Replication lag means a read after commit may be stale - use the primary for read-your-writes.
- Audit changes to sensitive tables within the same transaction where required.

## Deliverables

- Invariant list and chosen mechanism per race.
- Transaction code with conditional updates or explicit locks.
- Retry policy for `40001`/`40P01`.
- Concurrency tests demonstrating the fix.
- Isolation level documented per transaction.

## Completion Criteria

- [ ] Invariants stated and enforced (constraint or test).
- [ ] No unprotected read-modify-write.
- [ ] Isolation level explicit and justified.
- [ ] Locks acquired consistently; deadlocks handled.
- [ ] Serialization failures retried safely with backoff.
- [ ] Transactions short; no external calls inside.
- [ ] Concurrency tests pass repeatedly.
- [ ] Timeouts set; side effects after commit.
