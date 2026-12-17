---
name: go-concurrency
description: Design, review, and debug concurrent Go - goroutine lifetimes, channels, context, locks, backpressure, and shutdown.
license: MIT
metadata:
  halx:
    category: programming-languages
    subcategory: go
    version: 0.1.0
    maturity: reviewed
    language: go
    tags: [go, concurrency, goroutines, channels, context, race-detector, worker-pool]
    last_reviewed: "2026-12-16"
    references:
      - https://go.dev/doc/effective_go#concurrency
      - https://go.dev/blog/pipelines
      - https://pkg.go.dev/golang.org/x/sync/errgroup
      - https://go.dev/ref/mem
---

# Go Concurrency

## Mission and Scope

Write concurrent Go with explicit ownership, bounded resources, cancellation, and shutdown - and debug the failure modes (deadlocks, leaks, races, starvation) with evidence rather than guesses.

Concurrency here means goroutines, channels, `context`, `sync` primitives, and the standard patterns built on them.

## When to Use

Use when:

- Handling many concurrent requests, jobs, streams, or subscriptions.
- Writing a worker pool, pipeline, fan-out/fan-in, scheduler, or background consumer.
- Sharing state between goroutines and choosing between channels and locks.
- A program hangs, leaks memory, or fails only under load.
- Reviewing concurrent code for correctness.

When not to use:

- Sequential code is fast enough. Concurrency adds nondeterminism and debugging cost; do it for a measured reason (I/O latency, CPU parallelism, independent work).
- The problem is really about distributed coordination (locks across machines, queues) - see distributed systems skills.

## Required Inputs

- Go version (`go version`) - loop-variable semantics, `sync/atomic` types, `context.WithCancelCause`, and `min`/`max` are version-dependent.
- The workload shape: I/O-bound vs CPU-bound, expected concurrency, latency budget.
- Cancellation and shutdown requirements (signals, request context, deadlines).
- Bounded-resource limits (workers, queue depth, memory).
- Failure semantics: what happens to in-flight work when one item fails?

## Mental Model

1. **Every goroutine needs an owner and a stop condition.** Who starts it, who waits for it, how does it end? If you cannot answer, you have a leak.
2. **Channels transfer ownership.** The sender closes; the receiver never closes. One owner per channel. Pass `<-chan`/`chan<-` types to encode direction.
3. **Happens-before, not luck.** Channel send/receive, mutex unlock/lock, and atomics create ordering. A data race is undefined behaviour, even when it appears to work (`go test -race` is the evidence).
4. **Unbounded is a bug.** Unbounded goroutines, queues, or retries convert load spikes into outages.
5. **Cancellation is cooperative.** Every blocking operation must select on `ctx.Done()` or accept a context; nothing can be killed from outside.
6. **Do not communicate by sharing memory when a channel expresses ownership; do not force channels when a mutex is simpler.** Both are tools: channels for ownership/handoff, mutexes for protecting invariants around shared state.

## Workflow

### 1. Decide whether concurrency is justified

- I/O-bound and independent (multiple fetches, jobs): yes, with bounds.
- CPU-bound and parallelizable: yes, bounded by `GOMAXPROCS` heuristics, measured.
- Sequential dependency: no - keep it sequential.
- "It might be slow": measure first.

### 2. Define ownership, lifetime, and shutdown

```text
main -> starts N workers -> closes jobs -> workers drain -> wg.Wait -> close results -> main consumes
cancellation: SIGTERM -> cancel ctx -> workers select ctx.Done -> in-flight jobs finish or abort by policy
```

Write this in a comment before the code. Decide:

- What happens to in-flight work on shutdown: drain (graceful) or abort (fast)?
- Is the queue bounded, and who blocks when it is full?
- Is there a shutdown deadline?

### 3. Choose the primitive

| Need | Use |
| --- | --- |
| Wait for a group of independent calls, first error cancels the rest | `errgroup.Group` + `WithContext` |
| Bounded parallelism | `errgroup` with `SetLimit(n)`, or a semaphore channel |
| Producer/consumer decoupling | Buffered channel with a bounded size |
| Protect shared invariants | `sync.Mutex` (small critical section) |
| Read-mostly shared state (measured) | `sync.RWMutex` or copy-on-write |
| One-time init | `sync.OnceValues` |
| Deduplicate identical in-flight work | `singleflight.Group` |
| Counter/flag without lock | `sync/atomic` typed values |
| Periodic work | `time.Ticker` with `ctx` |
| Rate limit | `golang.org/x/time/rate` |
| Fan-out to many with cancellation | `context.WithCancelCause` + WaitGroup |

### 4. Bound everything

- Worker count: `n` = measured optimum, or resources (DB pool size, CPU, external rate limit), never `len(items)` goroutines.
- Queue depth: small and justified; backpressure is a feature.
- Timeouts: request context + per-operation `context.WithTimeout`.
- Retries: bounded attempts, backoff with jitter, only idempotent operations.
- Memory: streaming instead of collecting everything.

### 5. Propogate context correctly

```go
// ctx is the first parameter, not a struct field
func Process(ctx context.Context, id string) error {
    ctx, cancel := context.WithTimeout(ctx, 5*time.Second)
    defer cancel()
    ...
}
```

Rules: never store `ctx` in a struct; never pass `nil` (use `context.Background()` at the true root); check `ctx.Err()` when returning; use `context.Cause` for the reason when you cancel with a cause.

### 6. Implement the shutdown protocol

Verified example (this program is compiled and run with `-race` in the repository's validation):

```go
package main

import (
	"context"
	"fmt"
	"sync"
	"time"
)

// worker drains jobs until the channel closes or the context is cancelled.
func worker(ctx context.Context, jobs <-chan int, results chan<- int, wg *sync.WaitGroup) {
	defer wg.Done()
	for {
		select {
		case <-ctx.Done():
			return
		case job, ok := <-jobs:
			if !ok {
				return
			}
			select {
			case results <- job * 2:
			case <-ctx.Done():
				return
			}
		}
	}
}

func main() {
	ctx, cancel := context.WithTimeout(context.Background(), time.Second)
	defer cancel()

	jobs := make(chan int)
	results := make(chan int)
	var wg sync.WaitGroup
	for i := 0; i < 3; i++ {
		wg.Add(1)
		go worker(ctx, jobs, results, &wg)
	}

	go func() {
		defer close(jobs) // producer owns and closes jobs
		for i := 0; i < 10; i++ {
			select {
			case jobs <- i:
			case <-ctx.Done():
				return
			}
		}
	}()

	go func() {
		wg.Wait()
		close(results) // closer of results waits for all senders
	}()

	sum := 0
	for result := range results {
		sum += result
	}
	fmt.Println("sum:", sum, "cancelled:", ctx.Err() != nil)
}
```

Key properties: every goroutine has an exit path, the producer owns `jobs`, `results` is closed only after all senders finish, and cancellation unblocks every select.

### 7. Verify

```bash
gofmt -l .
go vet ./...
go test -race -count=10 ./...        # repetition shakes out order-dependent flakes
go test -run TestX -race -count=100  # targeted stress
```

Add `go.uber.org/goleak` to `TestMain` for packages that start goroutines, and benchmark throughput/latency before claiming improvement.

### 8. Debug the failure modes

| Symptom | Technique |
| --- | --- |
| Hang/deadlock | `SIGQUIT` to dump all goroutine stacks (`kill -QUIT <pid>`), or `pprof/goroutine?debug=2`; read what each goroutine waits on |
| Leak (memory/goroutines grow) | goroutine profile over time, `goleak`, heap profile; find goroutines blocked forever |
| Data race | `go test -race`; read both stacks; fix ownership, not with a bigger lock |
| Starvation/latency | block/mutex profiles, trace (`go tool trace`) |
| Thrashing under load | bound concurrency, check queue depth and downstream limits |

## Patterns

### Bounded fan-out with error propagation

```go
g, ctx := errgroup.WithContext(ctx)
g.SetLimit(8) // at most 8 in flight
for _, item := range items {
    g.Go(func() error {
        return process(ctx, item) // Go 1.22+: per-iteration item; older: item := item
    })
}
if err := g.Wait(); err != nil {
    return fmt.Errorf("process batch: %w", err)
}
```

### Pipeline with cancellation

```go
func generate(ctx context.Context, nums ...int) <-chan int {
    out := make(chan int)
    go func() {
        defer close(out)
        for _, n := range nums {
            select {
            case out <- n:
            case <-ctx.Done():
                return
            }
        }
    }()
    return out
}
```

### Semaphore

```go
sem := make(chan struct{}, limit)
for _, job := range jobs {
    sem <- struct{}{} // acquire (blocks = backpressure)
    go func(j Job) {
        defer func() { <-sem }()
        handle(j)
    }(job)
}
```

## Decision Guide

| Situation | Choice |
| --- | --- |
| Independent calls, need all results, first error wins | `errgroup.WithContext` |
| Shared counter or flag | `sync/atomic` typed values |
| Shared map/struct with invariants | `sync.Mutex`, critical section small |
| Handoff of ownership / streaming | Channels |
| Duplicate concurrent requests for the same key | `singleflight` |
| Protect against overload | Bounded queue + load shedding, not more goroutines |
| Long-lived background loop | Explicit `ctx`, ticker, shutdown signal, tests with a fake clock |
| Need ordering | Single consumer, or sequence numbers; channels do not preserve cross-sender order |

## Verification

- `go test -race -count=10` passes.
- Goroutine count returns to baseline after tests (`goleak`).
- Shutdown completes within the deadline under load.
- Under sustained overload, memory is bounded and latency degrades predictably (load test).
- Every channel has exactly one closer, documented.
- Every goroutine's exit path is testable.

## Common Mistakes

- **Goroutine leaks**: a goroutine blocked on a send nobody receives, or a ticker never stopped.
- **Closing from the receiver**, or double-closing, or sending on a closed channel.
- **Unbuffered channel deadlock**: producer and consumer in the same goroutine.
- **`wg.Add` inside the goroutine** (race with `Wait`); add before starting.
- **Copying a `sync.Mutex`/`WaitGroup`** (struct copies, range variables).
- **Holding a lock across I/O or a channel operation**.
- **`time.After` in a hot loop** (timer leak before Go 1.23); use `time.NewTimer`/ticker.
- **Unbounded goroutines per request** - a load spike becomes an outage.
- **Ignoring `ctx`** in a blocking call, so cancellation hangs.
- **Assuming `close(ch)` means "all work done"** without waiting for senders.
- **Using `select` without `default` as if it were non-blocking** when no case is ready.
- **Reasoning "no race observed" = no race.** Run the detector.
- **Shared `*http.Client` without limits**; per-request clients leak connections.

## Security Considerations

- **Resource exhaustion**: unbounded concurrency, queue growth, or request fan-out is a DoS vector. Bound and shed load.
- **Authorization races**: check-then-act on shared state (TOCTOU) - enforce invariants under the lock or in the database transaction, not in two goroutines.
- **Timeouts everywhere** for network and external calls; a missing timeout pins goroutines and memory.
- **Tenant fairness**: one tenant's slow jobs must not starve others - per-tenant limits or separate queues.
- **Data races on security state** (session maps, token caches) can be exploited; use proper synchronization and test with `-race`.
- **Secrets in shared buffers**: never reuse a buffer across goroutines without ownership; zero sensitive byte slices when done where feasible.
- **Panic in a goroutine crashes the process** unless recovered there; recover deliberately at worker boundaries and log without secrets.

## Deliverables

- Concurrent design with ownership/shutdown documented in comments.
- Bounded concurrency, explicit timeouts, cancellation propagation.
- Tests with `-race`, repetition, and leak detection.
- Benchmarks/load evidence for any performance claim.
- Failure-mode notes (what happens when a worker dies, queue fills, context cancels).

## Completion Criteria

- [ ] Concurrency justified by a measured need.
- [ ] Every goroutine has an owner, exit path, and wait mechanism.
- [ ] Channels have a single documented closer and correct direction types.
- [ ] All shared state is synchronized and `-race` clean.
- [ ] Concurrency, queue depth, retries, and memory are bounded.
- [ ] Context propagated; timeouts on external calls; shutdown tested.
- [ ] Leak detection and stress tests in CI.
- [ ] No lock held across I/O.

## References

- Effective Go, Concurrency: <https://go.dev/doc/effective_go#concurrency>
- Go Blog, "Go Concurrency Patterns: Pipelines and cancellation": <https://go.dev/blog/pipelines>
- The Go Memory Model: <https://go.dev/ref/mem>
- `errgroup`: <https://pkg.go.dev/golang.org/x/sync/errgroup>
