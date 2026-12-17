---
name: sqlite
description: Use SQLite correctly - WAL mode, busy timeouts, single-writer discipline, STRICT tables, pragmas, backups, and migrations.
license: MIT
metadata:
  halx:
    category: databases
    subcategory: sqlite
    version: 0.1.0
    maturity: reviewed
    language: null
    tags: [sqlite, embedded-database, wal, mobile, cli, testing, migrations]
    last_reviewed: "2026-12-17"
    references:
      - https://www.sqlite.org/whentouse.html
      - https://www.sqlite.org/pragma.html
      - https://www.sqlite.org/lang_transaction.html
---

# SQLite

## Mission and Scope

Use SQLite as what it is - a serverless, embedded, transactional SQL engine - correctly under concurrency, with durable settings, strict schemas, and safe migrations.

SQLite is excellent for mobile/desktop apps, CLIs, edge services, tests, and analytics on local files. It is not a network database.

## When to Use

Use when:

- The app is the database: mobile, desktop, CLI, embedded device.
- A local cache/offline store (see `offline-first-mobile`).
- Tests that need SQL without a server.
- Small single-node services with modest write concurrency.
- Data files that ship with an application.

When not to use:

- Multiple application servers need to write over a network (use PostgreSQL/MySQL; SQLite over NFS is dangerous).
- High write concurrency from many processes (it serializes writers).
- You need users/roles/permissions at the database level.
- Huge datasets with heavy concurrent analytics (consider DuckDB for analytics).

## Required Inputs

- Access model: one process, multiple processes, threads.
- Durability requirements (power loss?).
- Data sensitivity (encryption needed?).
- Platform (iOS/Android ship their own SQLite; versions differ).
- Size and growth.

## Workflow

### 1. Configure pragmas per connection

```sql
PRAGMA journal_mode = WAL;        -- readers don't block the writer; essential for concurrency
PRAGMA busy_timeout = 5000;       -- wait instead of immediate SQLITE_BUSY
PRAGMA foreign_keys = ON;         -- per connection, OFF by default
PRAGMA synchronous = NORMAL;      -- with WAL: durable against app crash, small window on power loss
                                 -- FULL for strict durability (slower)
PRAGMA wal_autocheckpoint = 1000;
PRAGMA temp_store = MEMORY;
```

Pragmas are per connection - apply them on every connection (connection init hook), not once at startup.

### 2. Model the schema

- Modern SQLite: `STRICT` tables to enforce types (`CREATE TABLE ... ) STRICT;`).
- `INTEGER PRIMARY KEY` is the rowid (fast); `WITHOUT ROWID` for pure composite-key tables.
- Store timestamps as ISO-8601 UTC text or integer epoch - pick one and document it.
- Booleans as `INTEGER CHECK (x IN (0,1))` (no native boolean in older versions; `TRUE/FALSE` are aliases since 3.23).
- Money as integer minor units.
- JSON via `json_*` functions where appropriate, but ordinary columns for queried fields.

### 3. Write transactions correctly

The default `BEGIN` is deferred: a transaction that starts reading and later writes can hit `SQLITE_BUSY` mid-way and fail after doing work.

```sql
BEGIN IMMEDIATE;   -- take the write lock up front (use for any transaction that writes)
UPDATE accounts SET balance = balance - 100 WHERE id = 1 AND balance >= 100;
UPDATE accounts SET balance = balance + 100 WHERE id = 2;
COMMIT;
```

Rules: short transactions; `BEGIN IMMEDIATE` for writes; retry on `SQLITE_BUSY`/`SQLITE_LOCKED` with backoff (busy_timeout handles most); never hold a write transaction across network or UI waits.

### 4. Concurrency model

- WAL: many concurrent readers + one writer.
- One writer at a time across the whole database file - serialize writes in the app (a single writer goroutine/queue) instead of fighting locks.
- Each thread/process needs its own connection (or a serialized pool).
- Checkpointing: long-lived read transactions block WAL checkpointing and the WAL grows - close read transactions promptly.
- `PRAGMA journal_size_limit` to cap WAL growth after checkpoints.

### 5. Index and query

- Index the columns you filter/join/sort by; `EXPLAIN QUERY PLAN` shows `SCAN` vs `SEARCH ... USING INDEX`.
- Avoid functions on indexed columns (sargability).
- Use `ANALYZE` to give the planner statistics.
- Beware of multi-column indexes and leftmost-prefix rules (same as other engines).
- `LIMIT` with deterministic `ORDER BY`.

### 6. Migrations

- Use `PRAGMA user_version` or a migrations table; apply migrations in a transaction.
- SQLite's `ALTER TABLE` is limited (add/rename column, rename table): recreate-and-copy for other changes:
  ```sql
  BEGIN;
  CREATE TABLE users_new (...) STRICT;
  INSERT INTO users_new SELECT ... FROM users;
  DROP TABLE users;
  ALTER TABLE users_new RENAME TO users;
  COMMIT;
  ```
- Test migrations against a copy of real data; back up first.

### 7. Backups

- Never copy the file while open (especially in WAL mode) - use the online backup API or `VACUUM INTO 'backup.db'`.
- Verify the backup by opening and running `PRAGMA integrity_check`.
- Encrypt if sensitive (SQLCipher or application-level; the file is plaintext by default).
- `PRAGMA integrity_check` on a schedule for critical stores.

### 8. Application patterns

- Go: `modernc.org/sqlite` (pure Go) or `mattn/go-sqlite3` (cgo); set `_pragma=busy_timeout(5000)` etc. in the DSN or per connection; use a single writer connection plus a read pool.
- Python: `sqlite3` stdlib; `check_same_thread`, WAL, `isolation_level=None` for explicit transactions.
- Android/iOS: Room/CoreData/Drift on top - same rules apply.

## Decision Guide

| Question | Rule |
| --- | --- |
| SQLite or PostgreSQL? | SQLite for embedded/single-node/low concurrency; Postgres for multi-client network apps. |
| WAL? | Yes for any concurrent access; not for network filesystems. |
| Synchronous mode? | NORMAL with WAL for most apps; FULL when a power loss must not lose the last commit. |
| Encryption? | SQLCipher or app-level when data at rest is sensitive (default file is plaintext).
| Many writers? | Serialize in the app; SQLite will not magically parallelize writes. |
| Analytics? | DuckDB may be better for large analytical files. |

## Verification

- `PRAGMA journal_mode` returns `wal`; `foreign_keys` is 1 on every connection.
- Concurrent read/write stress test passes with busy retries.
- `EXPLAIN QUERY PLAN` shows index use for critical queries.
- Backup created with the backup API and `integrity_check` passes.
- Migration tested on a copy with rollback.
- WAL size bounded under load.
- App handles `SQLITE_BUSY` without crashing.
- File permissions restrict access.

## Common Mistakes

- Default rollback journal with concurrent readers/writers causing `database is locked`.
- No `busy_timeout`.
- Foreign keys silently unenforced (per-connection pragma forgotten).
- Deferred transaction upgraded to write mid-way - busy after partial work.
- Long-lived read transactions blocking checkpoints (huge WAL).
- Copying the DB file while open.
- Using it over NFS.
- Assuming dynamic typing is validation (use STRICT).
- Schema changes via drop/recreate without a transaction.
- Unbounded writes from many threads.
- Not backing up mobile databases before migrations.
- Storing secrets in plaintext.

## Security Considerations

The database is a plaintext file: protect file permissions, encrypt sensitive data (SQLCipher/app-level), and wipe securely on logout where required. Do not expose the file via web servers. Parameterized statements prevent injection (SQLite has no user/permission model - the OS permissions are the security boundary). Keep the library updated (CVEs in extensions and older versions). Treat databases received from elsewhere as untrusted input.

## Deliverables

- Connection initialization (pragmas) for every connection.
- STRICT schema with documented types.
- Transaction discipline with retry.
- Indexed queries with plans.
- Migration system.
- Verified backup/restore.
- Concurrency model documented.

## Completion Criteria

- [ ] WAL + busy_timeout + foreign_keys per connection.
- [ ] Single-writer discipline or serialized writes.
- [ ] Short transactions; `BEGIN IMMEDIATE` for writes.
- [ ] Indexed critical queries verified.
- [ ] Migrations transactional and tested.
- [ ] Backup via API and integrity-checked.
- [ ] Encryption for sensitive data; file permissions set.
- [ ] Busy/locked errors handled gracefully.
