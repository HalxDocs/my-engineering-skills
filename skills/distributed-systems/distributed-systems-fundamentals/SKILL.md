---
name: distributed-systems-fundamentals
description: Reason about distributed systems - partial failure, timeouts, duplicates, clocks, consistency, and safety vs liveness.
license: MIT
metadata:
  halx:
    category: distributed-systems
    version: 0.1.0
    maturity: reviewed
    tags: [distributed-systems, partial-failure, consistency, cap, reliability, fundamentals]
    last_reviewed: "2026-12-16"
    references:
      - https://martin.kleppmann.com/2017/02/28/how-to-do-distributed-consistency.html
      - https://jepsen.io/consistency
      - https://aws.amazon.com/builders-library/
---

# Distributed Systems Fundamentals

## Mission and Scope

Build the mental model that prevents the classic distributed-systems mistakes: assuming the network is reliable, that timeouts cancel work, that messages arrive once, that clocks agree, or that "it worked in the happy path" implies safety.

This is the foundation skill. Specific mechanisms (retries, idempotency, consensus, messaging) have their own skills.

## When to Use

Use when:

- Designing any system with more than one process, machine, or network hop (including a service + database).
- Reviewing an architecture for failure behaviour.
- Debugging "impossible" intermittent behaviour.
- Making consistency or availability trade-offs explicit.

When not to use:

- Single-process, single-machine, no-network programs (still beware concurrency, but different discipline).
- You need a specific pattern - go to the matching skill.

## Required Inputs

- The interaction you are designing or debugging.
- Failure requirements: what must never be lost/duplicated/stale.
- Latency and availability targets.
- Deployment topology (regions, replicas, queues, caches).
- What the user observes on failure.

## Core Mental Model

### The eight fallacies (and their consequences)

1. **The network is reliable** -> messages are lost, connections reset mid-request.
2. **Latency is zero** -> every hop costs milliseconds; tails cost seconds.
3. **Bandwidth is infinite** -> large payloads and fan-out saturate links.
4. **The network is secure** -> internal traffic needs identity, authn, integrity.
5. **Topology doesn't change** -> IPs move, replicas fail over, pods restart.
6. **There is one administrator** -> multiple operators, deployments, and configs coexist.
7. **Transport cost is zero** -> serialization and retries are real work.
8. **The network is homogeneous** -> MTU, proxies, load balancers, and versions differ.

### What actually happens

- **Partial failure**: some components fail while others keep responding; you get slow, not just down.
- **Unbounded delay**: a request can take 30 s without failing; a timeout does not cancel the remote work.
- **Duplicates**: retries and redeliveries mean the same operation can execute twice.
- **Reordering**: messages arrive out of order; concurrent requests interleave.
- **No global clock**: clocks skew, jump, and disagree; timestamps are not causal order.
- **Pauses**: processes stop (GC, scheduling, VM migration) for arbitrary time - leases can expire while a node "believes" it is alive.
- **State divergence**: replicas can disagree, and healing requires convergence logic.

### Safety vs liveness

- **Safety**: "nothing bad happens" (never two charges, never lose an acked write). Violated by bugs, must never be violated by design.
- **Liveness**: "something good eventually happens" (eventually responds, eventually converges). Can be traded for safety under failure.

Under partition you choose which to preserve for a given operation. CAP applies only during a partition, and only to a read/write operation - it is not a general "pick two" label. PACELC adds the latency/consistency trade-off when there is no partition.

### Consistency is what the user observes

A store can be "eventually consistent" yet perfectly fine for the product, or "strongly consistent" and still surprise users across replicas. State the guarantee per operation: linearizable? read-your-writes? monotonic reads? bounded staleness? See `consistency-models`.

## Workflow

### 1. Write the failure model and requirements

```markdown
- Operation: charge a card once, return the receipt.
- Must never: double charge. May: fail with "unknown, retry later".
- May be stale: order list (up to 5 s).
- Availability target: 99.9% of charge attempts get a definitive answer in 3 s.
```

Name what is unacceptable (data loss, duplication, unauthorized read) versus what is tolerable (delay, degraded UI).

### 2. Choose the interaction style

| Style | Use when | Costs |
| --- | --- | --- |
| Synchronous RPC | User waits for the result | Coupled availability, latency chains, retries |
| Asynchronous message | Work can happen later | Delivery semantics, ordering, duplicates, DLQ |
| Shared database | One owner, simple | Coupling, contention, no encapsulation |
| Event log | Multiple consumers, replay | Schema evolution, lag, exactly-once effects |

Most systems mix them - decide per interaction, not per company.

### 3. Define time and cancellation

- A **deadline** propagates: caller sets 2 s total, each hop subtracts its budget.
- A **timeout** is not cancellation: the remote side may still complete. Design for that (idempotency, status queries, compensation).
- Budget retries inside the total deadline, never on top of it.

### 4. Define the duplicate story

For every mutating operation: can it be retried? Is there an idempotency key? Where is the dedupe record stored and for how long? What happens if the client retries after a crash? See `idempotency-and-exactly-once`.

### 5. Define the failure response per dependency

```markdown
| Dependency down | User sees | System does |
| Payment provider | "Payment pending, we will confirm" | Queue with idempotency key, reconcile |
| Read replica | Slightly stale list | Serve with staleness indicator |
| Auth service | 503 | Fail closed, never bypass auth |
```

Degrade, queue, fail fast, or compensate - explicitly.

### 6. Design observability in

Correlation ids across hops, traces with spans per dependency, metrics for retries/timeouts/queue age/error classes, and logs with the id (not the payload). You cannot debug what you cannot correlate.

### 7. Test failure modes, not just the happy path

Fault injection (toxiproxy, `tc`, chaos tooling, the queue's redelivery), kill processes mid-operation, add latency and partitions, replay duplicates, expire leases. Assert invariants (no double charge, no lost acked message) rather than exact outputs.

## Worked Scenario: Payment Timeout

```text
1. Client POSTs /pay with Idempotency-Key: K.
2. Service calls provider; provider charges, then the response is lost (timeout).
3. Naive retry without K -> second charge. With K -> provider returns the original result.
4. If the provider has no idempotency support: record state "unknown" before the call,
   query the provider by reference, or reconcile from statements; never blind-retry.
5. The user sees "pending" until reconciliation proves the outcome.
```

The lesson: the hard part is not calling the API, it is deciding what you know after a timeout.

## Decision Guide

| Question | Rule |
| --- | --- |
| Retry or fail? | Retry only idempotent operations, only transient classes, within the deadline. |
| Strong or eventual? | Match to user-visible correctness: money/auth = strong; feeds/caches = eventual with bounds. |
| Queue or RPC? | User waiting = RPC with deadline; can be deferred = queue. |
| Shared DB or service? | One owner and simple = DB; multiple consumers or independent deploys = service/events. |
| Add a cache? | Only with an invalidation story and staleness bound. |
| Multi-region? | Only with a data-conflict story (active-passive, CRDT, or partitioning by home region). |
| Lock? | Prefer leases with fencing tokens, or avoid via single-writer/partitioning. |

## Verification

- Invariants listed and tested under injected failures (duplicates, crashes, delays).
- Each dependency has a timeout, a failure behaviour, and a metric.
- Retried operations are idempotent (test with forced redelivery).
- Consistency guarantee is documented per operation and matches tests.
- No unbounded queues, retries, or fan-out.
- Clock assumptions are explicit (no correctness depending on wall-clock order).
- A trace of one request shows every hop.

## Common Mistakes

- **Distributed monolith**: services that must deploy together and share a database - all the coupling, none of the independence.
- **Retrying non-idempotent operations** - double charges, duplicate emails.
- **Timeout = cancel** assumption.
- **Exactly-once delivery** claimed; only exactly-once *effects* are achievable.
- **Ignoring tail latency**: p50 fast, p99 takes the service down through fan-out.
- **Shared database with implicit contracts** - every consumer knows every schema.
- **CAP as a design label** without stating which operation and what the user observes.
- **Clocks used for ordering** - use sequence numbers, Lamport clocks, or the database.
- **Locks without fencing** - the paused holder still acts after losing the lease.
- **Testing only the happy path** - distributed bugs live in the failure paths.
- **Unbounded retries/fan-out** - retry storms and metastable failures.

## Security Considerations

- Internal networks are not trusted: authenticate services (mTLS, workload identity), authorize each call, and encrypt in transit.
- Messages can be replayed or forged - sign or authenticate them; treat queue payloads as untrusted input.
- Dead-letter queues and traces often retain sensitive payloads - set retention and access controls.
- A timeout/retry path is an attack surface: bounded retries and rate limits protect against amplification.
- Partitioning and multi-tenancy: a message from tenant A must never mutate tenant B - carry and verify tenant identity, do not trust payload fields.
- Clock assumptions affect auth: token expiry must be checked server-side with skew tolerance, and revocation must not depend on clocks alone.

## Deliverables

- Failure model and invariants.
- Interaction diagram with sync/async boundaries.
- Deadline/timeout/cancellation plan.
- Duplicate/idempotency plan per mutating operation.
- Failure-response table per dependency.
- Consistency guarantees per operation.
- Observability plan and failure-injection tests.

## Completion Criteria

- [ ] Invariants written and each has a test under failure injection.
- [ ] Every remote call has a deadline and a failure behaviour.
- [ ] Every retryable mutation is idempotent.
- [ ] Consistency guarantee stated per operation.
- [ ] No clock-dependent correctness.
- [ ] Bounded queues, retries, concurrency.
- [ ] Observability: correlation ids, traces, metrics.
- [ ] Security: service identity, authorization, payload retention.
