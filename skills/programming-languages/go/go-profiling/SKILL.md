---
name: go-profiling
description: Measure before optimizing Go - pprof (CPU, heap, goroutine, mutex, block), benchmarks with benchstat, and go tool trace.
license: MIT
metadata:
  halx:
    category: programming-languages
    subcategory: go
    version: 0.1.0
    maturity: reviewed
    language: go
    tags: [go, profiling, pprof, benchmarking, performance, allocations, escape-analysis]
    last_reviewed: "2026-12-16"
    references:
      - https://go.dev/blog/pprof
      - https://pkg.go.dev/runtime/pprof
      - https://pkg.go.dev/golang.org/x/perf/cmd/benchstat
      - https://go.dev/doc/diagnostics
---

# Go Profiling and Performance

## Mission and Scope

Establish a measured baseline, collect the right profile, read it correctly, change one thing, and prove the effect with statistics. Optimize the bottleneck the data shows - never the one you imagined.

Covers CPU/heap/goroutine/mutex/block profiles, microbenchmarks, and `go tool trace` for latency. Architecture-level performance (caching, capacity) belongs to performance-engineering skills.

## When to Use

Use when:

- A service is slow, CPU-bound, allocating too much, or leaking memory.
- You are about to claim a change "improves performance".
- Choosing between implementations of a hot function.
- Investigating lock contention or goroutine growth.
- Adding performance regression guards to CI.

When not to use:

- No measured baseline exists yet and the code is clearly not hot - profile first, then decide.
- The problem is database query cost - start with `EXPLAIN ANALYZE` (database skills), then profile the Go side.
- The problem is network latency or a downstream service - measure end-to-end first.

## Required Inputs

- A representative workload: benchmark, load test, or production traffic profile.
- The go version and machine characteristics (CPU count matters).
- A reproducible command.
- Success criterion: latency, throughput, allocations, or memory ceiling.

## Workflow

### 1. Establish the baseline

Microbenchmark for a function, load test for a service, production metrics for a real incident. Record the number before touching code:

```bash
go test -run '^$' -bench=BenchmarkX -benchmem -count=10 . | tee old.txt
```

`-count=10` gives benchstat enough samples to decide whether a difference is real.

### 2. Pick the profile by question

| Question | Profile / tool | Command |
| --- | --- | --- |
| Where is CPU spent? | CPU | `-cpuprofile=cpu.out` |
| What allocates memory? | Heap (alloc_space/inuse_space) | `-memprofile=mem.out` |
| Why is memory retained? | Heap (inuse_space) + `GODEBUG=gctrace=1` | above |
| Goroutines piling up? | Goroutine | `pprof/goroutine?debug=2` |
| Stuck on locks? | Mutex + block | `-mutexprofile`, `-blockprofile` |
| Latency tail / scheduling? | Trace | `go tool trace trace.out` |
| Escapes to heap? | Compiler analysis | `go build -gcflags=-m` |
| GC pressure? | `GODEBUG=gctrace=1`, `runtime/metrics` | env |

### 3. Collect the profile

```bash
go test -run '^$' -bench=BenchmarkConcatBad -benchmem \
  -cpuprofile=cpu.out -memprofile=mem.out .
# service: import net/http/pprof on an admin-only port, then
curl -s -o cpu.out 'http://localhost:6060/debug/pprof/profile?seconds=30'
curl -s -o heap.out 'http://localhost:6060/debug/pprof/heap'
curl -s -o goroutine.txt 'http://localhost:6060/debug/pprof/goroutine?debug=2'
```

Collect under representative load and for long enough to be significant (seconds to minutes, not milliseconds).

### 4. Read the profile correctly

```bash
go tool pprof -top -nodecount=15 cpu.out
go tool pprof -list=ConcatBad cpu.out
go tool pprof -sample_index=alloc_space mem.out
go tool pprof -http=:8081 cpu.out   # flame graph/browser if available
```

Concepts:

- **flat**: time in this function itself. **cum**: time in it and everything it calls.
- A high `cum` on a runtime function (`runtime.concatstrings`) with your function below it means *your* code is driving it - look at the caller.
- Look for your package first, then runtime helpers it uses.
- Heap: `alloc_space` = total allocated (GC pressure), `inuse_space` = retained (leak vs. churn).
- Goroutine profile: count by stack; thousands of identical stacks = a leak or blocking bug.

### 5. Form a hypothesis and change one thing

Example: `concatstrings` dominates the CPU profile and `ConcatBad` owns 98% of alloc_space -> hypothesis: repeated string concatenation reallocates each iteration. Change one implementation, nothing else.

### 6. Verify with statistics

```bash
go test -run '^$' -bench=BenchmarkConcat -benchmem -count=10 . | tee new.txt
benchstat old.txt new.txt
```

Keep the change only if the difference is real and meaningful. Revert otherwise - including your own clever idea.

### 7. Guard against regressions

- Keep benchmarks next to the code.
- CI can compare against a stored baseline with a threshold (e.g. >10% regression fails) - use benchstat output or `benchstat -delta-test`.
- Never gate on absolute nanoseconds across different machines.

## Worked Example (measured)

Benchmark code (compiles and runs in the repository's validation):

```go
package prof

import (
	"strings"
	"testing"
)

func ConcatBad(items []string) string {
	out := ""
	for _, item := range items {
		out += item
	}
	return out
}

func ConcatGood(items []string) string {
	var b strings.Builder
	for _, item := range items {
		b.WriteString(item)
	}
	return b.String()
}

func ConcatBest(items []string) string {
	total := 0
	for _, item := range items {
		total += len(item)
	}
	var b strings.Builder
	b.Grow(total)
	for _, item := range items {
		b.WriteString(item)
	}
	return b.String()
}

var items = []string{"alpha", "beta", "gamma", "delta", "epsilon"}

func BenchmarkConcatBad(b *testing.B) {
	b.ReportAllocs()
	for i := 0; i < b.N; i++ {
		_ = ConcatBad(items)
	}
}

func BenchmarkConcatGood(b *testing.B) {
	b.ReportAllocs()
	for i := 0; i < b.N; i++ {
		_ = ConcatGood(items)
	}
}

func BenchmarkConcatBest(b *testing.B) {
	b.ReportAllocs()
	for i := 0; i < b.N; i++ {
		_ = ConcatBest(items)
	}
}
```

Measured on one machine (numbers are machine-specific; the *method* is the point):

```text
BenchmarkConcatBad-8     3495115   338.3 ns/op   88 B/op   4 allocs/op
BenchmarkConcatGood-8    5625396   218.2 ns/op   56 B/op   3 allocs/op
BenchmarkConcatBest-8   10145155   109.4 ns/op   32 B/op   1 allocs/op   # + b.Grow(total)
```

The heap profile attributed 98% of `alloc_space` to `ConcatBad`; the CPU profile showed `runtime.concatstrings` at the top. Builder without `Grow` still reallocates - measurement caught what intuition would have missed.

## Common Performance Wins (verify each)

| Pattern | Fix | Evidence needed |
| --- | --- | --- |
| String `+=` in loop | `strings.Builder` + `Grow` | CPU + alloc profile |
| Slice append without capacity | `make([]T, 0, n)` when n is known | Alloc profile |
| `fmt.Sprintf` in hot path | `strconv`, `strings.Builder`, direct writes | CPU profile |
| Repeated `regexp.MustCompile` | Compile once at package level | CPU profile |
| `[]byte(s)` / `string(b)` churn | Reuse buffers, `bytes.Buffer` | Alloc profile |
| Per-request `http.Client` | Shared, tuned client | Goroutine/conn stats |
| JSON encode/decode overhead | Measure; consider streaming or a faster encoder only if hot | CPU profile |
| Lock contention | Shorter critical section, sharding, atomics, single writer | Mutex/block profile |
| Many small allocations | Batch or `sync.Pool` (only if profile shows it) | Alloc profile |
| Reflection in hot path | Code generation or type switch | CPU profile |

## Benchmark Hygiene

- `b.ReportAllocs()` always; `-benchmem` always.
- Use the result (`sink = f(x)` or `_ =`) so the compiler cannot eliminate the call.
- Don't include setup in the timed loop: `b.ResetTimer()` after expensive setup.
- Prefer `b.Loop()` (Go 1.24+) where available; otherwise a standard `for i := 0; i < b.N; i++`.
- Never benchmark with `-race` (it distorts timing); use race for correctness.
- Benchmark on a quiet machine; `-count=10` and benchstat.
- `b.RunParallel` for concurrency-sensitive code.

## Decision Guide

| Symptom | First measurement |
| --- | --- |
| High CPU, latency normal | CPU profile |
| Memory grows over time | Heap `inuse_space` over time, goroutine count |
| GC pauses | `gctrace`, heap profile, reduce allocation rate |
| Latency spikes, CPU not saturated | `go tool trace` (scheduling, GC, blocking), block profile |
| Throughput plateaus | Mutex/block profile, pool stats, downstream limits |
| Slow startup | CPU profile of startup, lazy initialization |
| One endpoint slow | Trace that path, CPU profile under load |

## Verification

- Baseline and after profiles exist, with the same workload.
- benchstat shows a statistically significant improvement (or no regression).
- Load test shows the user-visible metric improved (p95/p99, throughput).
- Allocation count and bytes reduced when the claim is about GC pressure.
- No correctness loss: full test suite with `-race` passes.
- Benchmarks committed as regression guards.

## Common Mistakes

- **Optimizing without a profile** - you will improve the wrong thing.
- **Benchmarking with a dead-code-eliminated result** (no sink).
- **Single-run benchmarks** compared by eye.
- **Benchmarking with `-race`** or on a loaded laptop.
- **Reading `flat` when the answer is in `cum`** (or vice versa).
- **Optimizing runtime frames** instead of the caller that triggers them.
- **Heap `alloc_space` confused with a leak** - churn vs. retention.
- **Adding `sync.Pool`** without evidence; it can make things slower and more complex.
- **Micro-optimizing a function that is 1% of latency.**
- **Not re-running the full test suite** after the optimization.
- **Claiming a speedup from a different machine or dataset.**

## Security Considerations

- Profiling endpoints expose internals: serve `net/http/pprof` only on an admin/loopback port with authentication, never the public mux.
- Heap and goroutine profiles can contain secrets, tokens, and customer data - treat profile files as sensitive, do not commit them or upload them to public issue trackers.
- CPU profiling at high sample rates and `trace` have overhead; do not leave them enabled permanently in production without a plan.
- Profiles in CI artifacts: retention and access restricted.
- Optimizing can weaken safety (removing validation, bounds checks, locks) - never trade correctness or security for a benchmark.

## Deliverables

- Baseline and post-change benchmark/profile files (not committed unless small and useful).
- benchstat comparison showing the effect.
- Explanation of the bottleneck with profile evidence.
- Committed benchmarks/regression guard.
- Notes on rejected optimizations and why.

## Completion Criteria

- [ ] Baseline measured and recorded.
- [ ] Correct profile type collected under representative load.
- [ ] Bottleneck identified with evidence (not intuition).
- [ ] One change at a time, each measured.
- [ ] Statistical comparison (benchstat) shows the improvement.
- [ ] End-to-end metric improved or unchanged (no hidden regression).
- [ ] Full tests with `-race` pass.
- [ ] Benchmarks committed as guards.
- [ ] Profiles not committed if they contain sensitive data.
