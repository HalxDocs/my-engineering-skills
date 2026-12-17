---
name: distributed-transactions-and-sagas
description: Keep consistency across services - choose single-DB, outbox, saga, or 2PC; design compensations and durable state machines.
license: MIT
metadata:
  halx:
    category: distributed-systems
    version: 0.1.0
    maturity: reviewed
    tags: [distributed-systems, transactions, sagas, two-phase-commit, compensation, workflows, outbox]
    last_reviewed: "2026-12-16"
    references:
      - https://microservices.io/patterns/data/saga.html
      - https://www.cs.cornell.edu/courses/cs5414/2017fa/papers/2pc.pdf
      - https://temporal.io/blog/what-is-durable-execution
---

# Distributed Transactions and Sagas

## Mission and Scope

Preserve business invariants across multiple services or datastores without pretending a distributed ACID transaction is free. Choose between a single database, the outbox, a saga with compensations, or two-phase commit - and design each for partial failure, timeouts, duplicates, and operator intervention.

## When to Use

Use when:

- A business operation spans multiple services or databases (order + payment + inventory).
- A workflow has steps that must all succeed or be undone.
- Migrating away from a distributed transaction or shared database.
- Debugging inconsistent state after a partial failure.

When not to use:

- The data can live in one database - use a local transaction, the simplest correct option.
- The operation is a single-step mutation.
- You only need to publish an event after a commit - that is the outbox pattern.

## Required Inputs

- The business invariant (what must never be true: no order without payment, no double reservation).
- Steps, their side effects, and which are compensable and how.
- Failure windows: timeouts, crashes, duplicate messages.
- Acceptable intermediate states (what users see mid-saga).
- Regulatory/financial constraints on reversals.

## Options, Honestly Compared

| Approach | Consistency | Availability | Complexity | Use when |
| --- | --- | --- | --- | --- |
| Single database transaction | ACID | One DB | Low | Data can be co-located |
| Outbox + eventual consistency | Atomic publish; eventual downstream | High | Medium | Notifying others after a commit |
| Saga (orchestrated/choreographed) | Invariant via compensation; intermediate states visible | High | High | Long-running, multi-service business process |
| Two-phase commit (2PC) | Atomic commit (blocking) | Lower: coordinator/participant failures block | High ops cost | Rare, short, strongly consistent cross-resource operations (e.g. XA) |
| Consensus-replicated 2PC (e.g. Spanner-style) | Strong | Requires global consensus infrastructure | Very high | Organisations with the infrastructure |

Key truths:

- **Sagas do not give isolation.** Intermediate states are visible to other transactions; design for it (semantic locks, pending states).
- **2PC blocks** on coordinator failure and holds locks during prepare - it can reduce availability and cause outages.
- **Compensation is not rollback**: a refund is not a void, an email cannot be unsent, and inventory released may have been sold.

## Workflow: Saga Design

### 1. Model the state machine

```text
OrderPlaced
  -> InventoryReserved
  -> PaymentAuthorized
  -> PaymentCaptured
  -> OrderConfirmed

Any failure:
  -> (reverse completed steps) -> OrderCancelled / ManualReview
```

Persist every transition durably (a table or a durable-execution engine). In-memory orchestration loses the saga on restart.

### 2. Define steps and compensations

| Step | Action | Compensation | Notes |
| --- | --- | --- | --- |
| Reserve inventory | decrement available | release reservation | Idempotent by reservation id |
| Authorize payment | auth hold | void authorization | Void only before capture |
| Capture payment | charge | refund | Refund is a new financial event, not an erase |
| Confirm order | status = confirmed | none (commit point) | After this, no rollback - use forward recovery |

Rules:

- Place the **commit point** late; after it, only forward recovery (retry, manual fix), never "undo".
- Use pivot transactions (non-compensable) as a boundary: everything before can fail cleanly, everything after must complete.
- Compensations must be idempotent and retryable; they can fail too.
- For unknown outcomes (timeout), query the provider's state before compensating - never compensate blindly (you may cancel a success).

### 3. Orchestration vs choreography

| | Orchestration | Choreography |
| --- | --- | --- |
| Control | One coordinator with the state machine | Services react to events |
| Visibility | Single saga state, easy to debug | Distributed, harder to follow |
| Coupling | Coordinator knows steps | Services know events |
| Testing | Simulate the state machine | End-to-end events required |
| Best for | Complex, many steps, human intervention | Simple flows (2-3 steps), independent teams |

Start orchestrated for anything with more than a few steps or money involved.

### 4. Reliable messaging between steps

Use the outbox for every command/event, inbox/idempotency keys in every consumer, and timeouts with explicit retry policy. A saga driven by at-most-once messages loses steps.

### 5. Handle duplicates and concurrency

- Every step and compensation carries an idempotency key (saga id + step).
- Two concurrent sagas for the same order must not both reserve - use a conditional update on the order state.
- Duplicate "confirm" must not double-confirm.

### 6. Design the stuck path

What happens when compensation fails permanently (payment provider down, refund rejected)? Route to a `manual_review` state with the full context, alert a human, and provide tooling to retry or resolve. Silent inconsistency is the worst outcome.

## Worked Scenario: Place Order

```text
1. POST /orders -> create order (status=pending) with saga id, idempotent.
2. Reserve inventory (reservation id)   -- comp: release(reservation id)
3. Authorize payment (auth id)          -- comp: void(auth id)
4. Capture payment (charge id)          -- comp: refund(charge id)  [not equivalent!]
5. Confirm order                       [commit point]
6. Emit OrderConfirmed via outbox

Failure at 3: release inventory, cancel order, notify user.
Timeout at 4 (unknown): query provider by idempotency key before deciding.
Failure at 5: retry; if impossible, manual review - never refund silently.
```

## Decision Guide

| Question | Rule |
| --- | --- |
| Can one database own it? | Do that - local transactions are the best distributed transaction |
| Cross-service notification only? | Outbox, not saga |
| Multi-step business process with reversals? | Saga with durable state machine |
| Absolutely need atomic commit across resources? | 2PC, short-lived, with a reliable coordinator - and accept blocking |
| Long-running with humans/timers? | Durable execution engine |
| Compensation impossible (email, shipped goods)? | Move the step after the commit point or use forward recovery |
| Unknown provider outcome? | Query by idempotency key; do not blind-compensate |

## Verification

- Failure injected at every step: invariant holds (no order without payment, no inventory leak).
- Duplicate messages at every step: one effect.
- Orchestrator crash mid-saga: resumes from persisted state.
- Compensation failure: reaches manual review with context, alert fires.
- Timeout/unknown outcome: provider queried, no blind compensation.
- Concurrent sagas for the same entity: serialized by state condition.
- No step executes after the commit point in reverse direction.

## Common Mistakes

- **Compensating a success because of a timeout** - you may undo a completed charge.
- **Assuming saga = atomic** - intermediate states are visible.
- **In-memory orchestration** - lost on restart.
- **Non-idempotent steps** - duplicates on retry.
- **No manual path** for failed compensations.
- **2PC across services** with a flaky coordinator - blocked locks and outages.
- **Refund treated as "undo charge"** - accounting and user communication differ.
- **Compensation that itself needs compensation** (unbounded) - design the pivot instead.
- **Saga without timeouts** - stuck forever.
- **No observability** - you cannot see where a saga is.
- **Shared database used to fake atomicity** - that is not a distributed transaction, and coupling returns.

## Security Considerations

- Compensations move money - authorize them as strictly as the original action, and audit who/what triggered them.
- Saga state often contains PII and payment references - encrypt, restrict, and retain per policy.
- Replayed saga commands must not re-trigger effects - idempotency keys plus authorization.
- An attacker who can forge step events can drive a saga - authenticate and authorize every command.
- Manual-review tooling is privileged - require strong auth and audit logging.
- Do not log card data or secrets in saga transitions.

## Deliverables

- Invariant statement and chosen approach with rationale.
- Saga state machine (states, transitions, compensations, pivot/commit point).
- Durable state storage and resumption design.
- Idempotency keys per step.
- Stuck-saga runbook and manual review tooling.
- Failure-injection tests per step.
- Metrics: saga duration, stuck count, compensation failures, manual reviews.

## Completion Criteria

- [ ] Business invariant written and tested.
- [ ] Simplest sufficient approach chosen (single DB > outbox > saga > 2PC).
- [ ] State machine persisted; resumption after crash tested.
- [ ] Every step and compensation idempotent.
- [ ] Commit point and forward-recovery path defined.
- [ ] Unknown outcomes resolved by querying, not guessing.
- [ ] Compensation failures reach manual review with alerts.
- [ ] Concurrent sagas serialized per entity.
- [ ] Full context observable (saga id traces across services).
- [ ] Security: authorization of compensations, PII protection.
