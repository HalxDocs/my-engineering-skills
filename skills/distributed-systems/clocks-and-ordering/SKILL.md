---
name: clocks-and-ordering
description: Handle time correctly - wall vs monotonic clocks, skew, causality, Lamport/vector/HLC clocks, and timestamp pitfalls.
license: MIT
metadata:
  halx:
    category: distributed-systems
    version: 0.1.0
    maturity: reviewed
    tags: [distributed-systems, clocks, ordering, causality, lamport, vector-clock, hlc, time]
    last_reviewed: "2026-12-16"
    references:
      - https://martin.kleppmann.com/2018/01/23/clock-confusion.html
      - https://cse.buffalo.edu/~demirbas/publications/hlc.pdf
      - https://cloud.google.com/spanner/docs/true-time-external-consistency
---

# Clocks and Ordering

## Mission and Scope

Use time correctly in distributed code: distinguish wall-clock time from monotonic time, understand skew and jumps, order events by causality rather than timestamps when correctness depends on it, and know the practical options (sequence numbers, Lamport/vector clocks, HLCs, TrueTime-style bounds).

## When to Use

Use when:

- Ordering events, resolving conflicts, or deciding "which write is newer".
- Implementing TTLs, leases, token expiry, or rate limiting.
- Debugging "impossible" timeline behaviour or duplicate/out-of-order records.
- Choosing IDs (UUIDv7/ULID vs sequences).
- Reviewing any code comparing `time.Now()` across machines.

When not to use:

- Single process measuring elapsed time - use the monotonic clock and move on.
- Purely local scheduling with no correctness dependency.

## Required Inputs

- What needs ordering: events, writes, messages, tokens, leases.
- Whether concurrent events must be detected or can be arbitrarily ordered.
- Bounded skew assumptions (NTP quality, cloud provider guarantees).
- Failure model (pauses, partitions, clock jumps).

## The Model

### Two clocks in most languages

| Clock | Behaviour | Use for |
| --- | --- | --- |
| Wall clock (`time.Now()` in Go has both; `Date.now()`, `System.currentTimeMillis()`) | Can jump forward/backward (NTP, manual change) | Display, logs, coarse timestamps |
| Monotonic clock (`time.Since`, `process.hrtime`, Go's monotonic reading inside `time.Time`) | Never goes backwards, per machine, not comparable across machines | Timeouts, elapsed time, measuring |

Rule: durations and deadlines use monotonic time; cross-machine ordering never trusts wall clocks.

### Why wall clocks are unsafe for correctness

```text
Node A: write at 10:00:00.100 (clock +200 ms fast)
Node B: write at 10:00:00.000 (clock correct)
Last-writer-wins by timestamp picks A's write - but B's actually happened later.
If A's clock jumped backwards, "latest" queries silently lose data.
```

Sources of skew: quartz drift, NTP step corrections, VM pauses/live migration, leap seconds (some systems smear), timezone bugs (local vs UTC), and `timestamp` vs `timestamptz` in databases.

### Causality and logical clocks

- **Happens-before** (Lamport): A -> B if A could have influenced B (same process order, message send before receive, transitivity). Otherwise events are concurrent - and concurrent events have no "true" order.
- **Lamport clock**: counter incremented per event and max+1 on receive. Gives a total order consistent with causality, but cannot tell whether two events are concurrent.
- **Vector clock**: one counter per node; compare vectors to detect concurrency. Size grows with participants.
- **Hybrid logical clock (HLC)**: wall time plus a logical counter, bounded by max skew; close to real time while preserving causality. Used by several databases.
- **TrueTime**: the system exposes an uncertainty interval `[earliest, latest]` from GPS/atomic clocks; transactions wait out the uncertainty before committing (Spanner). Strong but infrastructurally expensive.

### Ordering without clocks

Sequence numbers, database LSNs, Kafka offsets, and per-key versions give exact order within their scope. Prefer them where the system provides them.

## Workflow

### 1. State the ordering requirement

```markdown
- Must order writes per account (version per row) - concurrency control in the DB.
- Display order of feed items - timestamp is fine (cosmetic).
- Token expiry - wall clock with bounded skew, checked server-side.
- Lease safety - bounded skew + fencing, not clock trust alone.
- Event replay - order per partition by offset, not by created_at.
```

### 2. Inventory every clock use

Grep for `time.Now`, `Date.now`, `currentTimeMillis`, `now()`, `created_at`, `expires_at`, `last_seen`, TTLs, and sorting by timestamp. Classify each as cosmetic, ordering-critical, expiry, or safety-critical.

### 3. Choose the mechanism per use

| Need | Mechanism |
| --- | --- |
| Measure latency | Monotonic |
| Human display | Wall clock, UTC |
| Per-entity write order | Row version / sequence / conditional update |
| Cross-service causal order | Causal metadata, HLC, or per-key partition ordering |
| Detect concurrent edits | Vector clocks / version vectors / CRDTs |
| Lease/leader safety | Fencing tokens, bounded skew, not clocks alone |
| Token expiry | Server-side wall clock with skew allowance, short TTL, revocation list |
| Unique sortable IDs | UUIDv7/ULID (time-ish) or DB sequence - know the trade-off (leaks time/rate) |
| Audit order | Append-only log with sequence, not timestamp sort |

### 4. Store time correctly

- UTC everywhere; `timestamptz` in PostgreSQL (not `timestamp`), `DATETIME(6)` in UTC in MySQL, RFC 3339 at boundaries.
- Know what `now()` means: in PostgreSQL it is transaction start; `clock_timestamp()` is the current instant; `statement_timestamp()` is statement start. Long transactions with `now()` are a classic bug.
- Do not derive ordering from `created_at` when a sequence exists.

### 5. Bound the impact of skew

- Leases: TTL >> max skew, renew early, fence every write.
- Expiry checks: allow small skew (e.g. ±60 s) for `nbf`/`exp`.
- Replay windows: HMAC timestamp + nonce store, not timestamp alone.
- Rate limits: monotonic or server-side counters, not client time.

### 6. Test clock behaviour

- Jump the clock (`libfaketime`, `date -s` in a container, VM suspend/resume).
- Pause a process past its lease and verify fencing.
- Reorder events and verify the consumer.
- Test timezone boundaries and DST transitions for date logic.
- Cross-machine skew simulation in integration tests.

## Worked Scenarios

**"Latest record" loses data.** A table upserts by `updated_at`; a node with a fast clock wins forever, a slow one never. Fix: per-row version with `UPDATE ... WHERE version = $expected`, or server-side sequence.

**Token accepted after revocation.** JWT `exp` checked with a skewed server clock. Fix: short TTLs, server-side clock discipline, revocation list for high-risk actions, fail closed on uncertainty.

**Lease expired but the worker kept writing.** Fix: epoch/fencing at the resource (see `consensus-and-leader-election`).

## Decision Guide

| Question | Rule |
| --- | --- |
| Sort by timestamp? | Only when order is cosmetic or clocks are single-node. |
| Detect concurrent writes? | Version column / conditional update (simple), vector clocks (multi-writer). |
| Need global order? | A log with offsets or a consensus-backed sequence - not wall time. |
| TTL? | Wall clock with skew tolerance; renew before expiry; fence safety-critical work. |
| Sortable ID? | UUIDv7/ULID if time-ordering helps; sequence if leakage matters. |
| Last-write-wins? | Only when losing writes is acceptable - say so. |

## Verification

- No correctness path compares wall-clock timestamps across machines.
- Monotonic clock used for durations/timeouts.
- Database time semantics verified (transaction vs statement time).
- Skew tests pass (clock jump, pause, timezone).
- Lease expiry cannot cause two writers (fencing test).
- Timestamps stored UTC with the right type.
- Event order proven by sequence/offset in tests.

## Common Mistakes

- Comparing `time.Now()` across machines for ordering.
- Using wall clock for elapsed time (NTP jumps back -> negative durations).
- `timestamp` instead of `timestamptz`; local time stored as UTC.
- `now()` in a long transaction assumed to be "current".
- Last-write-wins on critical data without acknowledging loss.
- Assuming NTP means synchronized clocks (it bounds skew, does not eliminate it).
- TTLs without skew tolerance.
- Sorting audit/event logs by `created_at`.
- Time-based IDs leaking rate or time (or breaking sortability when changed).
- Sleep-based synchronization in tests (clock-dependent flakes).

## Security Considerations

- Token validation (`exp`, `nbf`, `iat`) must be server-side with bounded skew; never trust client time.
- Replay protection needs nonces or server-side state, not just timestamps.
- Clock tampering on a host can defeat expiry - rely on server authority and revocation for high-risk operations.
- NTP is unauthenticated by default (spoofable); secure time matters for TLS and audit trails.
- Certificate validity and OCSP rely on time - fail closed when the clock is clearly wrong.
- TOTP windows are skew-tolerant by design; do not widen them carelessly.
- Audit logs should use sequence numbers so time manipulation cannot hide events.

## Deliverables

- Inventory of clock uses with classification.
- Mechanism chosen per use.
- Skew/fencing assumptions documented.
- Tests for clock jumps, pauses, timezones.
- UTC storage conventions.

## Completion Criteria

- [ ] Every clock use classified (cosmetic/ordering/expiry/safety).
- [ ] No cross-machine wall-clock ordering in correctness paths.
- [ ] Monotonic time for durations.
- [ ] UTC storage with correct DB types.
- [ ] Lease safety via fencing + bounded skew.
- [ ] Expiry and replay windows skew-tolerant.
- [ ] Clock-jump/pause/timezone tests pass.
- [ ] LWW data-loss policy explicit where used.
