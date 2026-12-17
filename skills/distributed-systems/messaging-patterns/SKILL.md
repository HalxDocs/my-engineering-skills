---
name: messaging-patterns
description: Pick and implement messaging patterns - queues, pub/sub, logs, outbox, inbox, sagas, DLQ - with explicit semantics.
license: MIT
metadata:
  halx:
    category: distributed-systems
    version: 0.1.0
    maturity: reviewed
    tags: [distributed-systems, messaging, queues, pub-sub, outbox, saga, kafka, sqs, event-driven]
    last_reviewed: "2026-12-16"
    references:
      - https://www.enterpriseintegrationpatterns.com/
      - https://microservices.io/patterns/
      - https://kafka.apache.org/documentation/
---

# Messaging Patterns

## Mission and Scope

Choose the right messaging shape for each interaction - queue, pub/sub, or log - and implement it with explicit delivery, ordering, retry, retention, and schema-evolution semantics. Messaging is not a magic decoupler; it moves coupling into time, ordering, and data contracts.

## When to Use

Use when:

- Work can happen asynchronously (emails, exports, webhooks, reconciliation).
- Decoupling producers and consumers or absorbing load spikes.
- Multiple consumers need the same event.
- Events must be replayed or audited.
- Designing sagas or integration with third parties.

When not to use:

- The caller needs the result now (use synchronous RPC with a deadline).
- The operation must be strongly consistent with the caller's transaction (use the database, then outbox).
- A single process can do the work simply.

## Required Inputs

- Interaction: work distribution, broadcast, or stream history.
- Delivery and ordering requirements.
- Consumer failure policy and backlog tolerance.
- Payload size, rate, retention, replay needs.
- Broker capabilities and limits.

## The Three Shapes

| Shape | Semantics | Use for | Examples |
| --- | --- | --- | --- |
| Queue (point-to-point) | One consumer gets each message | Work distribution | SQS, RabbitMQ queue, Postgres queue |
| Pub/sub | Every subscriber gets a copy | Notification, integration | SNS, RabbitMQ fanout, Redis pub/sub (fire-and-forget) |
| Log | Durable ordered append; consumers track offsets | Event sourcing, replay, streams | Kafka, Kinesis, Pulsar, Redis Streams |

Choose by semantics, not by fashion. A queue for broadcast loses messages; a log for task distribution requires consumer-group discipline.

## Patterns

| Pattern | Problem | Shape |
| --- | --- | --- |
| Competing consumers | Scale processing | Queue + N workers |
| Publish/subscribe | Notify many subsystems | Pub/sub |
| Transactional outbox | DB commit and event publish atomically | Table + relay |
| Inbox | Deduplicate delivered events | Consumer table + idempotency |
| Saga | Multi-step workflow with compensation | Choreography or orchestration |
| Claim check | Large payloads | Store blob, send reference |
| CDC (change data capture) | Stream DB changes | Log via WAL/binlog |
| Event-carried state transfer | Consumers avoid sync calls | Event with the needed fields |
| Request-reply over messaging | Async response | Reply queue + correlation id |
| Dead letter | Poison messages | DLQ topic/queue |
| Delayed message | Scheduled work | Broker delay or scheduler |
| Priority queue | Urgent work first | Only if the broker supports it; beware starvation |

## Workflow

### 1. Write the semantics contract

```markdown
- Delivery: at-least-once.
- Ordering: none required (jobs are independent), or per order_id.
- Retention: 7 days, replay allowed for reprocessing.
- Consumer failure: retry 3x with backoff, then DLQ with alert.
- Schema: versioned JSON with additive changes only; consumers ignore unknown fields.
```

If you cannot fill this in, you will discover it in production.

### 2. Design the message

- Stable id (idempotency key), type, version, timestamp, correlation id, producer, tenant.
- Small payload (reference blobs with a claim check).
- No secrets or unnecessary PII.
- Additive, backward-compatible schema evolution; never reuse field names with new meanings.
- Include enough state to be processed without a synchronous call when practical.

### 3. Produce reliably

- Publish after commit via the outbox (never inside a transaction that may roll back after publishing).
- Handle publish failure: retry; do not lose the business fact.
- Idempotent producer where supported.

### 4. Consume idempotently

- Deduplicate by message id (inbox table or idempotency key).
- Ack after durable processing.
- Bound concurrency and prefetch (see `go-worker-queues`).
- Validate payloads as untrusted input.

### 5. Order only where needed

Ordering costs throughput and requires partitioning. If ordering matters, choose a partition key (e.g. `order_id`) and document that order is guaranteed only per key. Global ordering is a single-consumer bottleneck - rarely worth it.

### 6. Plan retries, poison messages, and DLQ

- Retry only transient errors, bounded, with jitter.
- DLQ after max attempts; alert and provide a replay procedure with a fix.
- Never retry forever on a deterministic failure.

### 7. Sketch the topology

```text
api --outbox--> relay --> orders topic (key=order_id)
                             ├--> inventory consumer (idempotent)
                             └--> email consumer (idempotent)
                                   each: inbox -> effect -> ack
                                   failures -> DLQ -> alert
```

### 8. Observe

Consumer lag, oldest message age, processing duration, failure rate by type, DLQ depth, rebalance events, outbox backlog, end-to-end latency (produce -> effect). Alert on age, not just depth.

### 9. Evolve schemas safely

- Additive changes; default values for new fields.
- Consumers tolerate unknown fields and missing optional fields.
- Run old and new consumers during rollout.
- Deprecate fields with a migration plan, not a rename.

## Worked Scenario: Webhook Delivery

```text
Order service commits an order -> outbox row (event id, payload, target URL)
Relay claims rows (SKIP LOCKED) -> HTTP POST with HMAC signature and event id
Receiver retries/duplicates -> sender must use the event id for dedupe
Timeout -> unknown outcome -> retry with the same event id; receiver dedupes
5xx / network -> retry with backoff; 4xx -> do not retry (permanent) -> DLQ
Receiver down for hours -> bounded retries, then DLQ + alert, replay after recovery
```

The event id is the contract that makes at-least-once delivery safe.

## Decision Guide

| Question | Rule |
| --- | --- |
| Queue vs pub/sub? | One worker pool: queue. Many independent reactions: pub/sub or log. |
| Need replay? | Log with retention, or store events durably. |
| Ordering? | Partition by entity key; avoid global order. |
| Broker retry vs app retry? | One owner; avoid multiplying attempts. |
| Large payload? | Claim check (object storage + reference). |
| Cross-service transaction? | Outbox for publish; saga for compensation; never 2PC across teams if avoidable. |
| Managed or self-hosted? | Start managed unless you have a platform team; the semantics matter more than the software. |
| Sync or async? | User waiting: sync. Deferred/can fail later: async. |

## Verification

- Delivery semantics documented and tested (force redelivery).
- Duplicate message produces one effect.
- Ordering test per key (if promised).
- Poison message lands in DLQ with an alert.
- Backlog drains within capacity; lag alert fires.
- Schema evolution: old consumer handles new message (compatibility test).
- Outbox relay recovers after crash without losing or duplicating events (consumer dedupe covers duplicates).

## Common Mistakes

- **Publishing inside a DB transaction** before commit - phantom events on rollback.
- **Publishing after commit without outbox** - lost events on crash.
- **Assuming exactly-once delivery** from the broker.
- **No idempotency** in consumers.
- **Unbounded prefetch/workers** - memory blowup.
- **Global ordering requirement** by accident - throughput collapse.
- **Retry storms** across broker and app layers.
- **No DLQ monitoring** - silent loss.
- **Breaking schema changes** (rename/remove field) without a migration.
- **Large payloads** in the broker.
- **Treating a pub/sub fire-and-forget topic as durable**.
- **No correlation id** - impossible to trace.

## Security Considerations

- Messages are untrusted input: validate, bound size, reject malformed.
- Authenticate producers/consumers (TLS, SASL, IAM, mTLS); least privilege per topic.
- Encrypt sensitive payloads or use broker encryption; never put secrets in messages.
- Enforce tenant scoping in consumers; an event from tenant A must not mutate tenant B.
- DLQs and logs retain sensitive data - set retention and access controls.
- Prevent unauthorized replay: replaying events can re-trigger side effects; use idempotency and authorization.
- Sign webhooks (HMAC) and verify signatures with constant-time comparison, plus timestamp to prevent replay.

## Deliverables

- Messaging topology diagram.
- Semantics contract per channel.
- Versioned message schema.
- Idempotent consumers, retry/DLQ policy.
- Outbox/inbox where atomicity matters.
- Lag/age metrics and alerts.
- Replay runbook.

## Completion Criteria

- [ ] Shape (queue/pub-sub/log) justified per interaction.
- [ ] Delivery, ordering, retention documented.
- [ ] Producer reliability: outbox or equivalent.
- [ ] Consumer idempotency verified with duplicates.
- [ ] Retry classification and DLQ with alerting.
- [ ] Schema evolution is backward compatible (tested).
- [ ] Backpressure bounded.
- [ ] Lag/age metrics and replay procedure.
- [ ] Security: authn/authz, tenant scoping, no secrets in payloads.
