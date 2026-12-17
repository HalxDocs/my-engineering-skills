---
name: offline-first-mobile
description: Design mobile apps that work offline - local source of truth, sync protocol, conflict resolution, idempotent mutations, and honest UX states.
license: MIT
metadata:
  halx:
    category: mobile-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [mobile, offline-first, sync, sqlite, conflict-resolution, crdt, flutter, react-native]
    last_reviewed: "2026-12-16"
    references:
      - https://offlinefirst.org/
      - https://www.sqlite.org/whentouse.html
      - https://developer.android.com/topic/architecture/data-layer/offline-first
---

# Offline-First Mobile

## Mission and Scope

Design mobile apps where the local store is the source of truth for reads and writes, and a sync engine reconciles with the server safely: idempotent mutations, ordered application, conflict resolution with an explicit policy, background limits respected, and UX that tells the truth about pending data.

Applies to Flutter, React Native, native iOS/Android, and any client with intermittent connectivity.

## When to Use

Use when:

- Users work in elevators, factories, field sites, hospitals, or any flaky network.
- The app must feel instant regardless of network.
- Data must survive app restarts and be editable offline.
- You are debugging duplicates, lost edits, or sync loops.

When not to use:

- A thin client where every action requires a server (e.g. real-time payment authorization) - still handle network errors, but offline writes are not appropriate.
- Always-connected kiosks on reliable wired networks - a cache may suffice.

## Required Inputs

- Data model, ownership, and who may edit what.
- Conflict tolerance per entity (can two devices edit the same record?).
- Sensitivity of local data (PII, health, tokens).
- Platforms and background execution limits (iOS background fetch is not guaranteed; Android has WorkManager constraints).
- Identity/session lifecycle (offline after token expiry?).
- Expected offline duration (minutes vs weeks).

## Architecture

```text
UI -> repository -> local DB (SQLite/Room/Drift/CoreData/WatermelonDB)   [source of truth]
                         |
                         +-> mutation queue (op log: op id, entity, payload, base version)
                         +-> sync engine (push ops, pull changes, apply, resolve)
                                   |
                                   v
                              server API (change feed + idempotent mutations)
```

Principles:

1. **Local DB is the source of truth for the UI.** The server is a replication peer, not the only truth.
2. **Every mutation has a client-generated id** (op id / entity id) so retries are idempotent.
3. **Sync is a protocol**, versioned and testable, not `onRefresh { fetch(); }`.
4. **Conflicts are a product decision**, encoded in rules, not an afterthought.

## Workflow

### 1. Classify data

| Class | Example | Offline policy |
| --- | --- | --- |
| User-authored, conflict-tolerant | Notes, drafts | Full offline edit, merge or LWW with UI |
| User-authored, conflict-sensitive | Medical record, inventory count | Queue + server validation + conflict UI |
| Server-owned shared state | Account balance, bookings | Read cache with staleness indicator; writes require online or optimistic + authoritative response |
| Reference | Catalog, settings | Cache with TTL and refresh |
| Sensitive | Health data, tokens | Encrypted local storage, minimal retention |

### 2. Choose the local store and schema

- SQLite-based (Drift/Room/WatermelonDB/expo-sqlite) for relational data and queries; key-value for small state.
- Mirror server ids plus local ids; keep `updated_at`, `server_version`, `deleted_at`, and `sync_state` columns.
- Index by sync cursor and by pending state.
- Migrate the local schema like a real database (versioned migrations, tested with existing data).

### 3. Design the sync protocol

```text
PUSH: send queued ops (batch, ordered per entity) with op id + base version
      server: apply idempotently (dedupe by op id), validate, return results/conflicts
PULL: GET /changes?cursor=<server cursor>
      returns upserts and tombstones since the cursor, plus the next cursor
APPLY: in a transaction - merge into local DB, resolve conflicts, update cursor
```

Rules:

- Server change feed with a monotonic cursor (not timestamps alone).
- Tombstones for deletes (or deletes never resurrect on the next pull).
- Idempotency on the server keyed by op id (and per user).
- Ordering per entity; the server is the arbiter for shared entities.
- Backoff with jitter; do not retry a permanent 4xx forever.
- Batch and compress; respect metered networks.
- Sync on: app start, connectivity regained, push notification, periodic background (best-effort), user pull-to-refresh.

### 4. Resolve conflicts explicitly

| Strategy | Use when | Risk |
| --- | --- | --- |
| Server wins / client wins | Low-stakes fields | Lost edits |
| Last-write-wins by server time | Rare conflicts | Clock issues, silent loss |
| Optimistic concurrency (base version) | Records with an owner | User must resolve |
| Field-level merge | Different fields edited | Complexity |
| CRDT (counters, sets, text) | Concurrent edits expected | Payload growth, semantics |
| Manual conflict UI | Money, medical, inventory | User burden |

Show the user what happened ("your edit to note 12 was merged / needs review") rather than silently losing data. Never use LWW for records where losing an edit matters - say so in the design.

### 5. Queue mutations safely

- Persist the queue before the UI shows success (optimistic UI backed by the queue).
- Each op: id, entity, type (create/update/delete), payload, base version, created_at, attempts, last_error.
- Coalesce updates to the same entity where safe; never coalesce creates.
- Cap the queue and surface "pending sync" - an unbounded queue is a hidden outage.
- Retry with backoff; move permanently failing ops to a visible "needs attention" state.

### 6. UX states

```text
fresh        - last sync recent
offline      - banner, edits allowed per policy
syncing      - progress, non-blocking
pending      - per-item indicator ("1 change not yet synced")
conflict     - diff view, choose/merge
failed       - error with retry and details
stale        - data older than X, explicit timestamp
```

Never show a spinner over content you have locally. Do not claim "saved" when it is only queued - say "saved on device, will sync".

### 7. Security and lifecycle

- Encrypt sensitive local data (SQLCipher or platform encryption), keys in Keychain/Keystore.
- Tokens in secure storage, never in the local DB or logs.
- Logout: clear the local DB and queue (or encrypt per user and wipe keys); remote wipe on device loss.
- Offline after token expiry: decide (read-only cached view, re-auth required for writes).
- Data retention on device per privacy policy; screenshots of sensitive screens are a risk.

### 8. Test the hard cases

- Airplane mode: create/edit/delete, restart the app, then reconnect.
- Duplicate delivery: the same op sent twice -> one effect.
- Out-of-order pulls, deletes, and resurrect prevention.
- Two devices editing the same record.
- Clock skew on the device.
- Token expiry while offline.
- Local schema migration with existing user data.
- Large backlog sync and sync during app kill.
- Low storage.

## Decision Guide

| Question | Rule |
| --- | --- |
| Offline reads only or writes too? | Reads: cache with staleness. Writes: queue with explicit conflict policy. |
| Local DB or memory cache? | DB if it must survive restart or be queried. |
| Server-time or client-time? | Server is the ordering authority; client time only for display. |
| CRDT? | For collaborative concurrent edits where merge is well-defined; otherwise version + merge/UI. |
| Background sync? | Best-effort only; never rely on it for data safety - sync on foreground too. |
| Push notifications? | Trigger sync, do not carry the data (or use as a hint to pull). |
| LWW? | Only where losing an edit is acceptable, documented in the product. |

## Verification

- Offline CRUD + restart + reconnect works end to end.
- Replayed ops produce exactly one effect (server test).
- Conflict scenarios produce the documented outcome (merge/LWW/UI), not silent loss.
- Tombstones prevent resurrection (test).
- Queue is bounded and visible.
- Local schema migration preserves data.
- Tokens never in the DB/logs; logout wipes data.
- Sync errors back off and surface to the user.
- Battery/data impact measured.

## Common Mistakes

- Treating the local DB as a disposable cache when users expect their edits to survive.
- Firing network requests directly from UI events with no queue.
- Generating a new id per retry (duplicates).
- Pulling by `updated_at` only (misses rows, resurrects deletes).
- LWW on important records.
- No tombstones.
- Unbounded retry loops or queue growth.
- Assuming background sync runs.
- Assuming "network available" means the server is reachable.
- Not testing app kill during sync.
- Storing tokens/PII unencrypted.
- Sync logic duplicated in every screen instead of one engine.
- Treating a 4xx as retryable forever.

## Security Considerations

Local storage is a real data store: encrypt sensitive data, use platform secure storage for keys/tokens, and clear on logout/remote wipe. Treat pulled server data and local edits as untrusted when sending back - validate on the server. Enforce authorization server-side; an offline client can be modified. Avoid logging payloads with PII. Pin certificates only with a rotation plan (pinning breaks apps when certs rotate). Be careful with shared devices and backups (iCloud/Google backup of an unencrypted DB).

## Deliverables

- Data classification with offline policy per entity.
- Local schema with migrations.
- Versioned sync protocol (push/pull/cursor/tombstones).
- Conflict policy documented per entity and implemented.
- Bounded mutation queue with visible states.
- UX state design.
- Security: encryption, token storage, logout wipe.
- Test matrix for offline/conflict/duplicate scenarios.

## Completion Criteria

- [ ] Offline reads and permitted writes work across restart.
- [ ] Mutations idempotent (op ids) and server-deduped.
- [ ] Pull cursor + tombstones correct.
- [ ] Conflict policy per entity, implemented and tested.
- [ ] Queue bounded and surfaced.
- [ ] UX communicates pending/conflict/failure honestly.
- [ ] Local data encrypted where sensitive; logout wipes.
- [ ] Background sync treated as best-effort.
- [ ] Test matrix passes on device.
