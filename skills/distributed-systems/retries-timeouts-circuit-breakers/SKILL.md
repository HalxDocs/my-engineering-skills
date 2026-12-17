---
name: retries-timeouts-circuit-breakers
description: Make remote calls resilient - deadline budgets, safe retries with jitter, circuit breakers, bulkheads, and load shedding.
license: MIT
metadata:
  halx:
    category: distributed-systems
    version: 0.1.0
    maturity: reviewed
    tags: [distributed-systems, retries, timeouts, circuit-breaker, backoff, jitter, resilience, backpressure]
    last_reviewed: "2026-12-16"
    references:
      - https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/
      - https://grpc.io/docs/guides/retry/
      - https://sre.google/sre-book/handling-overload/
---

# Retries, Timeouts, and Circuit Breakers

## Mission and Scope

Make calls to remote dependencies fail in a controlled way: bounded time, bounded amplification, classified errors, and a clear degradation path. Without this discipline, one slow dependency becomes a full outage through retries and thread starvation.

## When to Use

Use when:

- Calling any network dependency (HTTP API, gRPC, database, queue, cache).
- Designing client configuration for a service.
- Debugging cascading failures, "context deadline exceeded" storms, or connection pool exhaustion.
- Reviewing resilience settings before launch.

When not to use:

- The operation is local and fast (pure function, in-memory map).
- You have not yet measured the dependency's latency and failure modes - measure first.

## Required Inputs

- Dependency latency distribution (p50/p95/p99) and error modes.
- End-to-end latency budget for the user-facing operation.
- Idempotency guarantees of each operation.
- Capacity limits of the dependency (RPS, connections).
- Desired behaviour when the dependency is down (fail fast, degrade, queue).

## Core Model

### Deadlines, not just timeouts

- **Per-attempt timeout**: how long one try may take.
- **Total deadline**: how long the whole operation (including retries) may take. Propagate it (`context.WithDeadline`, gRPC deadlines, `X-Request-Deadline` style headers where supported).
- Budget: `total = connect + queueing + attempts × (attempt timeout + backoff)`. Retries must fit inside the total, never extend it.

A timeout does not cancel the remote work. If the operation was a mutation, it may have succeeded anyway - retries require idempotency.

### Retry amplification

Each retrying layer multiplies load:

```text
client retries 3 × gateway retries 3 × service retries 3 = 27 attempts
```

Rules:

- Retry at **one** layer (usually the outermost caller that knows the operation's semantics), or use a retry budget.
- Cap attempts (2-4), cap total time, and add jitter.
- Retry budgets: retries allowed as a fraction of successful requests (e.g. 10%), so a dependency outage cannot be amplified unlimited.

### What is safe to retry

| Situation | Retry? |
| --- | --- |
| Connection refused / DNS transient | Yes (with backoff) |
| 503/504, 429 (respect Retry-After), gRPC UNAVAILABLE | Yes, if idempotent |
| Deadline exceeded before the server processed | Only if idempotent |
| 400/401/403/404/409/422 | No - the answer will not change |
| Serialization failure / deadlock (database) | Yes, transaction-level, if idempotent |
| Unknown outcome after timeout | Only with an idempotency key or status query |
| Auth token expired | Refresh once, then fail - do not loop |

Retrying without an idempotency key is how you get double charges.

### Backoff and jitter

Fixed or exponential backoff without jitter synchronizes clients into retry storms. Use full jitter:

```text
sleep = random(0, min(cap, base * 2^attempt))
```

Respect server hints (`Retry-After`) when present.

### Circuit breakers

Protect your service (and the dependency) when failure rate is high:

```text
closed   -> normal; count failures
open     -> fast-fail for cooldown; no calls
half-open -> allow a few probes; success closes, failure reopens
```

Rules: per dependency (not per endpoint explosion), trip on error rate over a window with a minimum volume, short cooldown, and fail with a defined degraded response. Breakers must fail **closed** for security-critical checks (auth), and may fail open only for non-critical enrichments.

### Bulkheads and load shedding

- Separate pools/limits per dependency so one slow dependency cannot starve the rest.
- Shed load when queues are full: return 429/503 with `Retry-After` rather than accepting unbounded work.
- Queue timeout: a request that waited too long is useless - drop it.

### Hedging (advanced)

Send a second request if the first is slow (p99), cancel the loser. Only for idempotent reads, with a strict budget - it multiplies load.

## Workflow

### 1. Write the latency budget

```markdown
- User-facing charge endpoint: 3 s p99.
- Auth check: 100 ms. Payment provider: 1.5 s. DB: 200 ms. Overhead: 200 ms.
- Retries: at most 1 extra attempt for the provider, within the same 3 s.
```

### 2. Classify errors

Map every error to `transient | permanent | unknown`, and record the class in metrics (`go-errors` has the taxonomy).

### 3. Confirm retry safety

For each mutating call: idempotency key? server-side dedupe? If not, do not retry - return the unknown state and reconcile.

### 4. Choose one retry owner and configure it

- Attempts: 2-3.
- Backoff: exponential, cap 1-2 s, full jitter.
- Total deadline enforced by context.
- Retry budget if the call volume is high.
- Never retry non-idempotent calls without keys.

### 5. Add the breaker and bulkhead per dependency

Configure thresholds from real data (error rate, volume), not guesses. Define the degraded response.

### 6. Verified retry helper

This compiles with `go vet` in the repository's validation (Go 1.22+ for `math/rand/v2`):

```go
package resilient

import (
	"context"
	"errors"
	"math/rand/v2"
	"time"
)

// ErrTransient marks failures that are safe to retry.
var ErrTransient = errors.New("transient")

// Do retries fn with exponential backoff and full jitter until it succeeds,
// returns a permanent error, exhausts attempts, or the context is done.
func Do(ctx context.Context, attempts int, fn func(context.Context) error) error {
	var err error
	for attempt := 0; attempt < attempts; attempt++ {
		if err = fn(ctx); err == nil {
			return nil
		}
		if !errors.Is(err, ErrTransient) {
			return err
		}
		delay := time.Duration(1<<attempt) * 50 * time.Millisecond
		if delay > 2*time.Second {
			delay = 2 * time.Second
		}
		select {
		case <-ctx.Done():
			return errors.Join(ctx.Err(), err)
		case <-time.After(time.Duration(rand.Int64N(int64(delay))) + 10*time.Millisecond):
		}
	}
	return err
}
```

Note what it does not do: no retry budget, no breaker, no `Retry-After` handling. Those are configuration around it, and the call's idempotency is the caller's responsibility.

### 7. Test the failure paths

- Inject latency and errors (toxiproxy, a fake server, chaos tooling).
- Assert: bounded attempts, bounded total time, correct error class, breaker opens/closes, no duplicate side effects.
- Run under load: retries must not increase total load unboundedly.

### 8. Observe

Metrics per dependency: attempts, retries, timeouts, breaker state, retry budget consumed, queue wait. Alert on breaker open duration and timeout rate, not only on error rate.

## Decision Guide

| Situation | Choice |
| --- | --- |
| Idempotent read, dependency flaky | 2-3 retries, jitter, same deadline |
| Non-idempotent write, no key | No retry; return unknown/pending and reconcile |
| Non-idempotent write, idempotency key | Retry within deadline |
| Dependency mostly down | Breaker open + fast fail/degrade |
| Slow but not failing | Timeout + hedge (reads) or shed load |
| User request waiting | Strict total deadline; fail fast over hanging |
| Background job | Longer deadline, but still bounded; retry later via queue |
| Auth dependency | Fail closed; short timeout; no retry storm |

## Verification

- Total operation time never exceeds the deadline under injected slowness (test it).
- Retry count matches configuration even with repeated failure.
- No retry on permanent errors (test with 400/404).
- Non-idempotent calls are never retried without a key (code review + test).
- Breaker transitions tested (closed -> open -> half-open -> closed).
- Load test shows bounded amplification during dependency failure.
- Retry-After honored where the server sends it.

## Common Mistakes

- **Retrying at several layers** - multiplicative storms.
- **Retrying POSTs without idempotency** - duplicates.
- **Retrying permanent errors** - wasted budget and delayed failure.
- **No jitter** - synchronized retries.
- **Timeout larger than the caller's deadline** - wasted work.
- **Retrying after the deadline** - the caller is gone.
- **Infinite retries** in a loop with no cap.
- **Breaker without a degraded path** - you just replaced errors with different errors.
- **Breaker per endpoint** - hundreds of independent states, no protection.
- **Ignoring `Retry-After`** - hammering a rate-limited service.
- **Retrying auth failures** in a tight loop.
- **Testing only the happy path** - the retry code is the least tested and most exercised under stress.

## Security Considerations

- Retries amplify attacks: a hostile or flapping upstream can consume your capacity - bound them.
- Never retry authentication/authorization failures automatically; refresh at most once and surface the failure.
- A breaker that fails **open** on an auth check is a security bypass - fail closed for security decisions.
- Idempotency keys must be unguessable and tenant-scoped, or a retry could replay another tenant's operation.
- Retry logs must not include request bodies with secrets.
- Respect rate limits; retry storms against third parties can violate their terms and your own availability.

## Deliverables

- Latency budget with per-dependency allocations.
- Error classification and retry policy per call.
- Breaker/bulkhead configuration and degraded responses.
- Verified retry helper or vetted client configuration.
- Failure-injection tests and metrics.

## Completion Criteria

- [ ] Every remote call has a total deadline and an attempt timeout.
- [ ] Retries only for classified transient errors on idempotent operations.
- [ ] Single retry owner; attempts, backoff, jitter, and cap configured.
- [ ] Amplification bounded (budget or low attempt count).
- [ ] Breaker and bulkhead per dependency with a degraded path.
- [ ] Auth failures fail closed and are not retried.
- [ ] Failure paths tested under injected latency/errors.
- [ ] Metrics for attempts, timeouts, breaker state, and queue wait.
