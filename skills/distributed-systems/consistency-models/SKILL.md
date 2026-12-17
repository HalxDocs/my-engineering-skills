---
name: consistency-models
description: Choose the right consistency contract per operation - linearizable, causal, session guarantees, or eventual - and test it.
license: MIT
metadata:
  halx:
    category: distributed-systems
    version: 0.1.0
    maturity: reviewed
    tags: [distributed-systems, consistency, linearizability, cap, pacelc, crdt, replication, isolation]
    last_reviewed: "2026-12-16"
    references:
      - https://jepsen.io/consistency
      - https://martin.kleppmann.com/2017/02/28/how-to-do-distributed-consistency.html
      - https://www.microsoft.com/en-us/research/publication/replicated-data-consistency-explained-through-baseball/
---

# Consistency Models

## Mission and Scope

Decide, per operation, what a read is allowed to return after a write, document it as a contract, and verify it. Most production bugs labelled "race condition" are actually a mismatch between the consistency the code assumed and the consistency the store provides.

## When to Use

Use when:

- Adding a cache, read replica, multi-region deployment, or async projection.
- A user reports "I saved it and it shows the old value".
- Choosing a database or isolation level.
- Reviewing code that reads its own writes across services.

When not to use:

- Single-node, single-connection, no-cache systems with serial execution.
- The question is really about transaction isolation inside one database (related, but use the database skill for lock-level detail).

## Required Inputs

- The operations and what the user must observe after each write.
- Storage topology: replicas, caches, async projections, regions.
- Failure assumptions (partitions, replica lag, node crashes).
- Business consequences of stale or lost data.

## The Ladder (strongest to weakest)

| Model | Guarantee (informal) | Typical cost |
| --- | --- | --- |
| Linearizable | Every operation appears atomic and in real-time order; a read sees the latest completed write | Coordination, latency, reduced availability under partition |
| Sequential | All operations appear in *some* total order consistent with each client's order | Lower, but still a single history |
| Causal | Operations ordered by cause-effect (if A happened-before B, everyone sees A before B); concurrent writes may be ordered differently | No coordination for concurrent writes; needs causal metadata |
| Read-your-writes | A client sees its own writes | Sticky routing or version tracking |
| Monotonic reads | A client never goes backwards in time (no read of older data after newer) | Sticky replica |
| Monotonic writes | A client's writes are applied in order | Per-client ordering |
| Eventual | Replicas converge if writes stop | Cheapest, weakest |

Session guarantees (read-your-writes, monotonic reads/writes, writes-follow-reads) are practical middle grounds: they are per-session properties that fix most user-visible weirdness without global coordination.

## CAP and PACELC, Precisely

- **CAP** applies only during a network partition, and only to a specific read/write operation: you can keep linearizability (C) or availability (A), not both for that operation. A system can be CP for payments and AP for a feed.
- **PACELC**: else (no partition), there is still a latency vs. consistency trade-off.
- Baseball analogy (Mike Cattell / Dan Abadi): a batter's stats may be stale (eventual) but a score is exact (linearizable). Choose per data, not per company.

## Worked Anomalies

```text
Read-your-writes violation:
  User saves profile -> write goes to primary
  Redirect -> read goes to lagging replica -> old profile shown

Monotonic reads violation:
  Read replica B (new) -> refresh -> replica A (old) -> data "travels back"

Lost update:
  Two requests read balance=100, both write 110 -> one increment lost
  Fix: atomic UPDATE ... SET x = x + 1, or SELECT FOR UPDATE, or optimistic version

Write skew:
  Two transactions each check "at least 2 doctors on call" and both remove one
  Fix: SERIALIZABLE, or materialize the conflict (lock a shared row)

Causal inversion:
  Comment visible before the post it replies to (different replicas/queues)
  Fix: causal ordering or read-your-writes per entity
```

## Workflow

### 1. State the contract per operation

```markdown
- GET /account: must reflect the caller's own last deposit (read-your-writes).
- GET /feed: eventual, staleness <= 30 s, monotonic reads per user.
- POST /transfer: linearizable at the database (single primary, serializable).
- Search index: eventual <= 60 s, acceptable to miss a new document.
```

Write the guarantee the **user observes**, not the database's marketing term.

### 2. Map each read to a source

```text
write -> primary
immediate read after write (same user) -> primary or session-pinned replica
other users' reads -> replica (stale ok)
cache -> with TTL + versioned invalidation
```

Rules: read from the primary after writes that matter; pin the session otherwise; versioned caches (`ETag`, `updated_at`).

### 3. Choose mechanisms

- **Single primary** for strong consistency - simple, bounded by one region's latency/availability.
- **Quorum reads/writes** (R + W > N) for linearizable-ish reads - understand that this is not a full proof (see Jepsen on stale reads with quorums).
- **Causal consistency** via version vectors or databases that support it - good default for collaborative data.
- **Session guarantees** via sticky routing or client-side version tracking - cheap and effective.
- **CRDTs** for offline/concurrent writers where merge semantics exist (counters, sets, text) - understand their semantics before using them.
- **Bounded staleness** via timestamps: reject a read older than N seconds.
- **Idempotent commands + reconciliation** when consistency cannot be guaranteed at the read.

### 4. Handle the stale-read-after-write path explicitly

The most common production bug: write to primary, redirect, read from replica. Fixes: read from primary for the next read, pass a minimum version (read at least `LSN`/`version`), or pin the session for a short window.

### 5. Reason about partitions

During a partition, decide per operation: refuse (CP: error, no wrong answer), or serve stale (AP) and reconcile later. For money and auth, refuse rather than guess. Reconcile conflicts with a defined rule (last-writer-wins is a data-loss policy - say so if chosen).

### 6. Test the guarantees

- Inject replica lag (pause replication, add delay) and assert no read-your-writes violation for the critical flows.
- Concurrent writers: run the anomaly scenario (lost update, write skew) and assert the invariant holds.
- Partition the network (toxiproxy/`tc`) and assert the documented behaviour.
- Jepsen-style histories for critical stores, or `porcupine` (Go) for linearizability checking against a recorded history.
- Chaos tests in staging, not production, until mature.

### 7. Document and observe

- Contract in the API docs and code comments.
- Metrics: replication lag, cache hit/miss, staleness age, conflict rate, retry due to version mismatch.
- Dashboards for lag; alerts when lag exceeds the promised staleness.

## Decision Guide

| Data / operation | Minimum model |
| --- | --- |
| Money movement, balances | Linearizable at the ledger; idempotent commands |
| Authentication, permissions, revocation | Linearizable or fail-closed on staleness |
| Order state after user action | Read-your-writes |
| User profile after edit | Read-your-writes |
| Feed, search, analytics | Eventual with a staleness bound |
| Collaborative editing | Causal + CRDT/OT merge |
| Inventory reservation | Strong (conditional write / row lock) |
| Config/flags | Monotonic reads; bounded staleness |
| Audit log | Causal or linearizable append; never lose events |
| Cross-region reads | Bounded staleness + monotonic reads |

## Verification

- Contract documented per operation.
- Tests inject lag/partition and assert the contract.
- Invariants (balance never negative, no double spend) tested under concurrency.
- Session guarantees tested across replica switches.
- Conflict resolution defined and tested.
- Metrics for lag and staleness exist; alerts match the promise.

## Common Mistakes

- **Assuming a database's default replication gives read-your-writes** - it usually does not.
- **Cache invalidation ignored** - stale reads long after the TTL you assumed.
- **Quorum = linearizable** assumption without understanding read/write rules and session guarantees.
- **"Eventually consistent" without a bound** - eventually can be never.
- **Last-writer-wins without saying it loses data.**
- **Testing only single-threaded flows.**
- **Mixing transaction isolation with cross-service consistency** - serializable inside one DB does not order two services.
- **Using wall-clock timestamps to decide which write is newer** across machines (clock skew).
- **Authorization checks against stale replicas** - a revoked user keeps access.

## Security Considerations

- Stale authorization is a security vulnerability: after revocation, fail closed until the primary confirms, or keep TTLs very short.
- Tenant isolation must hold under eventual consistency - never let a stale replica serve another tenant's data.
- Caches of auth decisions need explicit invalidation on permission change.
- Conflict resolution must not let an attacker's write win silently (e.g. LWW on a security field).
- Audit logs must be durable before acknowledging the action (write-ahead), not eventually consistent.

## Deliverables

- Per-operation consistency contract.
- Read/write routing map (primary, replica, cache, pinned session).
- Mechanism choices and their limitations.
- Conflict resolution policy.
- Failure-injection tests.
- Lag/staleness metrics and alerts.

## Completion Criteria

- [ ] Every operation has a stated consistency guarantee.
- [ ] Read-your-writes for user actions that display their own data.
- [ ] Replica/cache routing documented.
- [ ] Partition behaviour decided per operation (refuse vs. serve stale).
- [ ] Conflict policy defined (and honest about data loss).
- [ ] Authorization path fails closed on staleness.
- [ ] Invariants and session guarantees tested with injected lag.
- [ ] Lag metrics and alerts in place.
