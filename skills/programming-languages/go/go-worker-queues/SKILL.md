---
name: go-worker-queues
description: Build reliable Go queue consumers - delivery semantics, acks, retries, idempotency, dead letters, and graceful drain.
license: MIT
metadata:
  halx:
    category: programming-languages
    subcategory: go
    version: 0.1.0
    maturity: reviewed
    language: go
    tags: [go, queues, workers, background-jobs, idempotency, retries, dead-letter, kafka, sqs]
    last_reviewed: "2026-12-16"
    references:
      - https://www.postgresql.org/docs/current/sql-select.html#SQL-FOR-UPDATE-SHARE
      - https://microservices.io/patterns/data/transactional-outbox.html
      - https://go.dev/blog/context
---

# Go Worker Pools and Queue Consumers

## Mission and Scope

Process background work reliably: define delivery semantics, acknowledge only after durable success, make effects idempotent, retry only what is safe, quarantine poison messages, drain gracefully, and observe backlog. Works with any queue (channels, SQS, Kafka, Redis Streams, Postgres, Temporal-style workflows).

## When to Use

Use when:

- Consuming jobs from a queue, stream, or outbox table.
- Running background workers (emails, webhooks, exports, reconciliation).
- Debugging duplicates, lost jobs, stuck consumers, or unbounded backlogs.
- Designing retry and dead-letter behaviour.

When not to use:

- Synchronous request handling (`go-http-services`).
- Pure concurrency patterns with no delivery semantics (`go-concurrency`).
- Long-running distributed workflows with timers and human steps - consider durable execution (distributed systems skills).

## Required Inputs

- Queue technology and its semantics: at-least-once, at-most-once, ordering, visibility timeout, max message size, retention.
- Job contract: payload, idempotency key, versioning.
- Side effects and whether they are idempotent.
- Throughput, latency, and backlog tolerance.
- Poison-message policy and DLQ replay procedure.

## Semantics First

- **At-most-once**: process, then ack. Crash after process = lost work (acceptable only for non-critical work).
- **At-least-once**: process, then ack. Crash before ack = redelivery = duplicate work. **This is the normal choice** - duplicates are handled by idempotency.
- **Exactly-once delivery** does not exist in general. Exactly-once *effects* are achievable with idempotent processing plus a durable dedupe key, or with a transactional outbox/inbox.

Design consequence: every consumer must assume the same message can arrive twice, out of order, and after a long delay.

## Workflow

### 1. Choose the substrate

| Option | Use when | Caveats |
| --- | --- | --- |
| In-process channel | Single binary, no durability needed | Lost on crash; backpressure is natural |
| Postgres `FOR UPDATE SKIP LOCKED` + outbox | You already run Postgres, need durability and transactions | Polling latency; index and vacuum care |
| SQS | Managed, simple, at-least-once | Visibility timeout, 256 KB limit, no ordering (or FIFO with limits) |
| Kafka | Ordered streams, replay, high throughput | Consumer groups, offsets, rebalance; you own the processing semantics |
| Redis Streams | Lightweight, consumer groups | Memory-bound; persistence caveats |
| Durable execution (Temporal-style) | Multi-step workflows, timers, compensation | Operational and conceptual overhead |

Rule: match the tool to the durability and ordering you need - not the other way around.

### 2. Define the job contract

```json
{
  "id": "evt_01J...",
  "type": "email.send",
  "version": 2,
  "attempt": 1,
  "created_at": "2026-12-16T10:00:00Z",
  "payload": { "to": "user@example.com", "template": "welcome" }
}
```

| Field | Meaning |
| --- | --- |
| `id` | Stable idempotency key across retries and redeliveries |
| `type` | Handler routing key |
| `version` | Payload schema version |
| `attempt` | Set by the broker/consumer, not the producer |
| `created_at` | Producer timestamp (UTC) |
| `payload` | Immutable, validated, size-bounded data |

Rules: immutable payload, versioned schema with backward-compatible decoding, idempotency key stable across retries, no secrets in the payload, size bounded.

### 3. Consumer loop

```text
fetch (with context)
  -> decode + validate
  -> dedupe check (durable key)
  -> handle with a per-job timeout
  -> on success: record result + ack
  -> on transient failure: nack / let visibility expire, with backoff
  -> on permanent failure or max attempts: DLQ + ack
```

Ack only after the side effect is durable. If you ack then fail, the job is lost; if you fail then ack, it is retried.

### 4. Bound concurrency and prefetch

- Worker count sized to dependencies (DB pool, external rate limits), not `runtime.NumCPU()` by reflex.
- Prefetch small (often 1-10 per consumer) or you hoard messages while idle.
- Backpressure: when downstream is slow, stop fetching rather than growing memory.

### 5. Make effects idempotent

Two layers:

1. **In-process dedupe** while a job is in flight or recently succeeded (see the verified example).
2. **Durable dedupe** for correctness across restarts: a unique key in the database written in the same transaction as the side effect, or `SET NX` with a TTL in Redis, or an inbox table.

```sql
INSERT INTO processed_jobs (job_id) VALUES ($1) ON CONFLICT DO NOTHING;
-- if 0 rows affected, the job was already processed: ack and return
```

Idempotency is a property of the *effect*, not of the queue: charging a payment twice is wrong even if both messages were "delivered once".

### 6. Retry with classification and jitter

- Retry only transient failures (network, 429/503, deadlock, timeout), with exponential backoff + jitter.
- Do not retry validation errors, 4xx that will not change, or constraint violations - send to DLQ.
- Cap attempts; record the attempt count in the message or a store.
- Respect the queue's retry mechanism where it exists; do not stack two retry systems (broker + in-code) without understanding the multiplication.

### 7. Verified example

This package compiles with `go vet` in the repository's validation:

```go
package worker

import (
	"context"
	"errors"
	"fmt"
	"sync"
	"time"
)

type Job struct {
	ID   string
	Body string
}

type Handler func(context.Context, Job) error

// Process drains jobs with bounded concurrency, retries transient failures,
// and sends permanently failed jobs to deadLetter.
func Process(ctx context.Context, jobs <-chan Job, workers int, handle Handler, deadLetter func(Job, error)) error {
	var wg sync.WaitGroup
	for i := 0; i < workers; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for {
				select {
				case <-ctx.Done():
					return
				case job, ok := <-jobs:
					if !ok {
						return
					}
					err := withRetry(ctx, 3, func(ctx context.Context) error {
						return handle(ctx, job)
					})
					if err != nil && !errors.Is(err, context.Canceled) {
						deadLetter(job, err)
					}
				}
			}
		}()
	}
	wg.Wait()
	return ctx.Err()
}

// ErrTransient marks failures that are safe to retry.
var ErrTransient = errors.New("transient")

func withRetry(ctx context.Context, attempts int, fn func(context.Context) error) error {
	var err error
	for attempt := 0; attempt < attempts; attempt++ {
		if err = fn(ctx); err == nil {
			return nil
		}
		if !errors.Is(err, ErrTransient) {
			return err
		}
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(time.Duration(1<<attempt) * 10 * time.Millisecond):
		}
	}
	return fmt.Errorf("after %d attempts: %w", attempts, err)
}

// Idempotency suppresses duplicate side effects after redelivery.
// It is per-process only: durable deduplication belongs in the database
// (unique constraint) or a shared store with a TTL.
type Idempotency struct {
	mu      sync.Mutex
	entries map[string]*entry
}

type entry struct {
	done chan struct{}
	err  error
}

func NewIdempotency() *Idempotency { return &Idempotency{entries: map[string]*entry{}} }

// Do runs fn at most once per key while it is in flight or after it succeeds.
// A failed attempt is forgotten so a retry can run it again.
func (i *Idempotency) Do(key string, fn func() error) error {
	i.mu.Lock()
	if e, ok := i.entries[key]; ok {
		i.mu.Unlock()
		<-e.done
		return e.err
	}
	e := &entry{done: make(chan struct{})}
	i.entries[key] = e
	i.mu.Unlock()

	e.err = fn()
	if e.err != nil {
		i.mu.Lock()
		delete(i.entries, key)
		i.mu.Unlock()
	}
	close(e.done)
	return e.err
}
```

Note what the example is and is not: `Process` is a bounded pool with retry and DLQ routing; it does not implement broker acks, which are broker-specific and must wrap `handle` (ack on success, nack on error).

### 8. Graceful shutdown

1. Stop fetching new work (worker framework: `Stop()`; channels: close the producer side).
2. Let in-flight jobs finish within a deadline (`ctx` with timeout), then cancel.
3. Ack committed work; leave unacked work for redelivery.
4. Flush metrics/logs, then exit 0.

Test it: send SIGTERM under load and assert no job is lost and none is processed twice without idempotency protection.

### 9. Observe the pipeline

Metrics: queue depth, oldest message age, processing duration histogram, success/failure by type, retries, DLQ size, consumer lag. Alerts on backlog age (not just size) and DLQ growth. Traces per job with the job id as correlation.

## Decision Guide

| Question | Rule |
| --- | --- |
| Ack before or after work? | After durable success. |
| Retry here or in the broker? | Pick one layer; broker retry usually needs less code. |
| How many workers? | Downstream capacity (pool size, rate limit), measured. |
| Ordering required? | Partition by entity key; otherwise process in any order. |
| Poison message? | DLQ after max attempts, with an alert and a replay procedure. |
| Duplicate side effect? | Durable idempotency key, not in-memory alone. |
| Long jobs? | Heartbeat/extend visibility, or break into steps. |
| Queue in the database? | `SKIP LOCKED` + outbox; keep transactions short. |

## Verification

- Integration test against the real broker (or a faithful fake) with redelivery forced.
- Kill the consumer mid-job: no lost job, duplicates handled by idempotency.
- Retry classification test: transient retried, permanent sent to DLQ.
- Shutdown under load drains within the deadline.
- Backlog test: slow downstream does not cause unbounded memory.
- Metrics show depth, age, failures.

## Common Mistakes

- **Acking before the side effect** - lost jobs.
- **Assuming the message arrives once** - duplicates are normal.
- **Retrying permanent failures** - infinite poison loop.
- **No DLQ or an ignored DLQ** - silent data loss.
- **Unbounded prefetch/workers** - memory blowup and downstream collapse.
- **Two retry layers multiplying attempts** (broker x in-code).
- **No per-job timeout** - one hung job blocks a worker forever.
- **Ordering assumed without partitioning**.
- **Shutdown that kills in-flight work** or hangs forever.
- **In-memory idempotency presented as exactly-once** across restarts.
- **Logging payloads with PII/secret**.
- **Not versioning the job schema** - old workers crash on new messages.

## Security Considerations

- Treat job payloads as untrusted: validate and decode with size limits; they may come from other systems or attackers.
- Never put credentials or sensitive data in queue payloads; pass references to secrets.
- Enforce tenant scoping inside the handler; a job from tenant A must not touch tenant B.
- Restrict who can produce to the queue; a queue is an input surface.
- DLQs retain failed payloads (often sensitive): restrict access and expire data.
- Bound retries and resource usage - a poisoned message is a DoS vector.
- Log job ids and types, not bodies.

## Deliverables

- Job contract with schema version and idempotency key.
- Consumer with bounded concurrency, retry classification, DLQ, and graceful drain.
- Durable idempotency where effects are not naturally idempotent.
- Integration tests including redelivery and shutdown.
- Metrics, alerts, DLQ replay runbook.

## Completion Criteria

- [ ] Delivery semantics documented; duplicates handled.
- [ ] Ack only after durable success.
- [ ] Bounded workers, prefetch, and per-job timeouts.
- [ ] Retry only transient classes, with backoff and jitter.
- [ ] Poison messages quarantined with alerting and replay procedure.
- [ ] Shutdown drains safely within a deadline (tested).
- [ ] Durable idempotency for non-idempotent effects.
- [ ] Metrics for depth, age, failures, DLQ; alerts actionable.
- [ ] Payloads validated, no secrets, tenant-scoped.
