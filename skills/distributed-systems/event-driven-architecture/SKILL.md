---
name: event-driven-architecture
description: Design events as contracts - notification vs state transfer vs event sourcing, CQRS projections, schemas, replay, and deletion.
license: MIT
metadata:
  halx:
    category: distributed-systems
    version: 0.1.0
    maturity: reviewed
    tags: [distributed-systems, event-driven, event-sourcing, cqrs, domain-events, schema-evolution, projections]
    last_reviewed: "2026-12-16"
    references:
      - https://martinfowler.com/articles/201701-event-driven.html
      - https://microservices.io/patterns/data/event-sourcing.html
      - https://www.confluent.io/blog/event-sourcing-cqrs-stream-processing-apache-kafka-whats-the-difference/
---

# Event-Driven Architecture

## Mission and Scope

Use events as first-class contracts between components: distinguish commands, domain events, and integration events; choose between simple notification, event-carried state transfer, event sourcing, and CQRS; evolve schemas; replay safely; and handle the hard parts (idempotency, projections, deletion, audit).

## When to Use

Use when:

- Multiple consumers need to react to the same business fact.
- You need an audit trail or the ability to rebuild read models.
- You want temporal queries ("what did this look like on date X").
- Services must evolve independently without synchronous coupling.
- You are considering event sourcing or CQRS and need an honest evaluation.

When not to use:

- One consumer, one action - a direct call or a queue job is simpler.
- CRUD with no audit/replay/multi-consumer needs - events add ceremony.
- The team cannot operate projections, replay, and schema evolution yet.

## Required Inputs

- Business facts that matter and who consumes them.
- Consistency needs of each consumer (immediate? eventual? bounded lag?).
- Retention, privacy, and deletion obligations (events are hard to delete).
- Event volume and replay cost.
- Team maturity with async systems.

## Vocabulary

| Term | Meaning |
| --- | --- |
| Command | Intent to change state (`PlaceOrder`); can be rejected |
| Domain event | Something that happened inside a boundary (`OrderPlaced`), past tense, immutable |
| Integration event | Published contract for other services, versioned, often with a subset of fields |
| Event notification | Thin event: "something changed, go query" |
| Event-carried state transfer | Fat event: contains the data consumers need |
| Event sourcing | The event log *is* the source of truth; state is a fold over events |
| CQRS | Separate write model and read model(s); not the same as event sourcing |

## Trade-offs

| Style | Use when | Costs |
| --- | --- | --- |
| Pub/sub notification | Consumers need to fetch fresh state | Chatty; consumer queries the producer's API |
| Event-carried state transfer | Consumers need data without a sync call | Bigger payloads, data duplication, PII spread |
| Event sourcing | Audit, temporal queries, rebuildable projections, complex domain | Schema evolution, snapshots, deletion, eventual consistency, higher skill |
| CQRS | Read/write shapes differ, multiple read models | Projection lag, rebuild operations, dual model maintenance |

Event sourcing is not required for event-driven architecture. Most successful systems use events for integration and a normal database for state.

## Workflow

### 1. Start from the reason

Write one sentence: "We need events because <audit | multiple consumers | replay | decoupling | temporal query>." If the reason is vague, use a simple queue.

### 2. Model the events

- Past tense, domain language: `PaymentCaptured`, not `CapturePayment` (that is a command).
- Include: event id, type, version, occurred-at (informational), producer, correlation/causation ids, tenant, and the smallest sufficient payload.
- Immutable. Corrections are new events (`RefundIssued`, `OrderCorrected`), never edits.
- Separate the internal domain event from the published integration event (they evolve differently).

### 3. Choose thin vs fat

| Need | Event |
| --- | --- |
| Consumer always needs full data | Carry it (state transfer) |
| Consumer varies / data is sensitive | Thin + authenticated query API |
| High volume, large payload | Claim check (reference) |

Fat events reduce coupling at read time but spread PII and require more schema discipline.

### 4. Publish reliably

Use the transactional outbox (business write + event row in one DB transaction, relay publishes). Never dual-write DB + broker. Consumers dedupe by event id (inbox).

### 5. Design consumers

- Idempotent by event id.
- Ordering only per partition key (e.g. `order_id`).
- Tolerate gaps and replays; projections must be rebuildable from zero.
- Classify retryable vs poison; DLQ with replay tooling.
- Bound lag: alert on age, not just count.

### 6. Event sourcing specifics (if chosen)

```text
Command -> load aggregate from events -> validate -> append new event(s)
        -> optimistic concurrency (expected version) -> commit
Projections: subscribe to the log -> build read models -> track offset
Snapshots: periodic aggregate state to bound replay time
```

Hard problems you must plan:

- **Schema evolution**: version events and *upcast* on read; never edit stored events in place.
- **Deletion / GDPR**: events are immutable history with PII. Use crypto-shredding (per-subject keys), payload separation, or tombstone events with a documented policy. Consult legal requirements; "we cannot delete" is not acceptable.
- **Projection rebuild**: how long does a cold rebuild take? Can you run it in parallel and swap?
- **Concurrency**: version checks per aggregate stream.
- **Snapshots** must be derivable and invalidatable.
- **Tooling**: inspecting streams, replaying a subset, repairing projections.

### 7. CQRS projections

- One projection per read model, each with an offset checkpoint.
- Idempotent upserts keyed by event id or entity version (replay must not double-apply).
- Lag metrics and staleness indicators in the UI if the lag is user-visible.
- Rebuild path: shadow projection + swap; never block the live one.
- Read-your-writes for a user who just issued a command: return the write result directly, or read from the write model, or wait for the projection offset.

### 8. Operate

Retention (forever for the event store, bounded for integration topics), archival, replay procedures with rate limits, poison-event handling, access control, and cost monitoring. An event log that grows forever with full payloads is a privacy and cost problem.

## Worked Scenario: Ledger

| Requirement | Simple table | Event-sourced ledger |
| --- | --- | --- |
| Current balance | Easy | Projection (eventually consistent) |
| Audit of every change | Needs audit table anyway | Native |
| "Balance on 1 March" | Hard | Replay to date |
| Fix a mistake | UPDATE | Correction event, full history |
| Schema changes | Migration | Event versioning + upcasting |
| Delete a customer | DELETE | Crypto-shredding + policy |

Verdict: event sourcing earns its cost when audit/temporal queries are core requirements; a normal ledger table with an append-only journal is often enough.

## Decision Guide

| Question | Rule |
| --- | --- |
| Events or direct calls? | Multiple independent consumers or deferrable work -> events; immediate result -> call. |
| Thin or fat? | Fat only when consumers always need the data and PII spread is acceptable. |
| Event sourcing? | Only with audit/temporal/rebuild as core needs and the team able to operate it. |
| CQRS? | When read and write shapes genuinely differ; not by default. |
| Where to project? | In the consuming service, with its own offset. |
| Replay strategy? | Shadow rebuild + swap; rate-limited; idempotent. |
| Delete PII? | Crypto-shredding or documented tombstone policy before storing it. |

## Verification

- Event schemas versioned; old consumers handle new events (compatibility test).
- Projection rebuild from zero produces the same read model.
- Duplicate event -> one effect.
- Out-of-order per key handled or prevented by partitioning.
- Replay does not double-apply (idempotency test).
- Lag alerting and staleness UX.
- PII deletion procedure tested.
- Event store audit access controlled.

## Common Mistakes

- **Dual writes** (DB + broker) instead of outbox.
- **Events as RPC** (`DoThisCommand` named as an event, expecting a response).
- **Mutable events** or editing history.
- **Thin events everywhere** forcing synchronous queries for every consumer.
- **Event sourcing for CRUD** - complexity without benefit.
- **CQRS without lag handling** - users see their own write disappear.
- **No projection rebuild path** - a bug poisons the read model forever.
- **Breaking schema changes** in published events.
- **Unbounded event store** with payload PII forever.
- **Consumers not idempotent** - replays duplicate effects.
- **Ordering assumed globally**.
- **No correlation/causation ids** - impossible to trace.

## Security Considerations

- Events replicate data everywhere: classify payloads, minimize PII, encrypt, and set retention.
- Deletion obligations require a designed mechanism (crypto-shredding, payload separation) before events are stored.
- Access control per topic/stream; consumers should not read tenants they serve.
- Replay is a privileged operation: it can re-trigger effects and expose historical data - authorize and audit it.
- Tamper-evidence matters for audit streams (signing, hash chaining) if the log is evidence.
- Treat event payloads as untrusted input in consumers.
- Log metadata, not payloads.

## Deliverables

- Event catalogue with schemas and versions.
- Style decision (notification/state transfer/sourcing/CQRS) with rationale.
- Outbox/inbox and consumer idempotency design.
- Projection and rebuild plan.
- Retention, deletion, and replay procedures.
- Compatibility and failure tests.

## Completion Criteria

- [ ] Events justified by a stated need, not fashion.
- [ ] Event catalogue with past-tense names, versioned schemas, metadata ids.
- [ ] Reliable publication (outbox) and idempotent consumption.
- [ ] Ordering contract per key.
- [ ] Projections rebuildable and offset-tracked; lag monitored.
- [ ] Read-your-writes plan for command initiators.
- [ ] Schema evolution (upcasting) and compatibility tests.
- [ ] PII retention/deletion resolved.
- [ ] Replay and DLQ runbooks; replay authorized.
- [ ] Event store access controlled and monitored.
