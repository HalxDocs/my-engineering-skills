---
name: go-production-operations
description: Run Go in production - static builds and provenance, GOMAXPROCS/GOMEMLIMIT, GC behaviour, health checks, shutdown, pprof, and incident dumps.
license: MIT
metadata:
  halx:
    category: programming-languages
    subcategory: go
    version: 0.1.0
    maturity: reviewed
    language: go
    tags: [go, production, runtime, gomaxprocs, gomemlimit, gc, pprof, observability, deployment]
    last_reviewed: "2026-12-17"
    references:
      - https://go.dev/doc/gc-guide
      - https://pkg.go.dev/runtime/debug
      - https://go.dev/doc/diagnostics
---

# Go Production Operations

## Mission and Scope

Run Go binaries predictably in containers and on hosts: correct resource limits, GC behaviour under load, build provenance, health semantics, graceful shutdown, safe profiling, and a toolkit for live incidents.

Go's runtime is a large part of production behaviour - treat GOMAXPROCS, GOMEMLIMIT, and GOGC as configuration that must be measured, not defaults to ignore.

## When to Use

Use when:

- Deploying a Go service and setting container resources.
- Diagnosing latency spikes, OOMKills, GC pauses, or CPU throttling.
- Adding pprof/metrics/version endpoints.
- Writing a production runbook for a Go binary.

When not to use:

- Local debugging a single function (`go-profiling`).
- HTTP server configuration (`go-http-services`).
- Kubernetes manifests (`kubernetes-production`).

## Required Inputs

- Container CPU/memory limits (or host specs).
- Workload: latency sensitivity, throughput, allocation rate.
- Go version (`go version`) - container-awareness and GC behaviour change across releases.
- Deployment model (Kubernetes, systemd, bare binary).
- SLOs.

## Workflow

### 1. Build reproducibly with provenance

```bash
CGO_ENABLED=0 go build -trimpath \
  -ldflags "-s -w -X main.version=${VERSION} -X main.commit=${GIT_SHA} -X main.date=${BUILD_DATE}" \
  -o bin/service ./cmd/service
```

- Static binary (`CGO_ENABLED=0`) unless a dependency needs cgo - then use a minimal runtime image.
- `-trimpath` for reproducibility and no local paths in the binary.
- Version/commit/date via ldflags; expose them at `/version` or via build info.
- Generate an SBOM, sign the artifact, pin the Go toolchain version in CI.

Verified build-info pattern (compiles and runs in the repository's validation):

```go
package main

import (
	"fmt"
	"runtime"
	"runtime/debug"
)

// Build metadata is available at runtime; inject the version with -ldflags.
var version = "dev"

func main() {
	info, ok := debug.ReadBuildInfo()
	if !ok {
		fmt.Println("no build info")
		return
	}
	fmt.Println("version:", version, "go:", info.GoVersion)
	for _, setting := range info.Settings {
		if setting.Key == "vcs.revision" {
			fmt.Println("commit:", setting.Value)
		}
	}
	fmt.Println("gomaxprocs:", runtime.GOMAXPROCS(0), "numcpu:", runtime.NumCPU())
}
```

### 2. Set runtime limits from the container limits

```text
container memory limit: 512 Mi
GOMEMLIMIT:              460 Mi   (below the limit - the runtime does NOT know the cgroup limit)
GOGC:                    100 default, lower (e.g. 50) to trade CPU for memory
GOMAXPROCS:              leave default on recent Go (container-aware) or set to the CPU limit
```

Rules:

- Go does not automatically respect the container memory limit for GC (GOMEMLIMIT must be set) unless the platform does it for you. Without it, the heap can grow past the limit and the kernel OOM-kills the process.
- `GOMEMLIMIT` above the container limit = OOMKill; far below = GC thrash (high CPU, latency). Measure.
- CPU limits cause throttling: many goroutines on few CPUs still run, but slower. `GOMAXPROCS` should match the CPU quota where the runtime is not aware.
- Container-aware GOMAXPROCS arrived in recent Go releases (1.25+); verify your version's behaviour instead of assuming.
- Tune with `GODEBUG=gctrace=1` locally or in staging, then load test.

### 3. Health and lifecycle

- Liveness: is the process functional (not deadlocked)? Keep it cheap and dependency-free.
- Readiness: can it serve traffic now (dependencies, migrations, warmup)?
- Startup: slow initialization.
- Shutdown: on SIGTERM - stop accepting, drain, finish in-flight within the deadline, exit 0.
- `preStop` sleep to let load balancers remove the endpoint before the process stops.
- `terminationGracePeriodSeconds` > shutdown deadline.

### 4. Observability

- Prometheus metrics: request rate/errors/duration, goroutines, GC cycles/pause, heap in use, pool stats, queue depth.
- OpenTelemetry traces with propagation across HTTP/gRPC/DB.
- `slog` JSON logs with request id, level, and no PII.
- pprof on an **admin port only**: `/debug/pprof/{profile,heap,goroutine,mutex,block}`.

### 5. Capacity and GC behaviour

- Load test at 2x expected peak; watch p99, GC CPU %, heap growth, and goroutine count.
- A high allocation rate shows up as GC CPU - reduce allocations (profile) before raising limits.
- Leave headroom: a service at 90% memory has no room for a traffic spike.
- Set `MaxOpenConns` for the DB below the database's capacity.

### 6. Incident toolkit

```bash
# all goroutine stacks (safe, non-destructive)
kill -QUIT "$PID"          # writes to stderr / container logs
curl -s 'http://admin:6060/debug/pprof/goroutine?debug=2'
# heap
curl -s -o heap.out 'http://admin:6060/debug/pprof/heap'
# 30s CPU profile
curl -s -o cpu.out 'http://admin:6060/debug/pprof/profile?seconds=30'
go tool pprof -top heap.out
```

For OOMKilled containers, ensure the app writes a heap profile on memory pressure if feasible; otherwise reproduce with a load test at the same limit. `GOTRACEBACK=all`/`crash` for fatal dumps (careful: large output).

### 7. Deploy safely

- Digest-pinned image, non-root user, read-only FS, dropped capabilities (`container-security`).
- Rollout with canary and SLO-based abort (`deployment-and-rollback`).
- Config validated at startup; fail fast on bad values.
- No pprof/metrics on the public port.
- Feature flags for risky behaviour.

## Decision Guide

| Question | Rule |
| --- | --- |
| Static or cgo binary? | Static unless a dependency requires cgo; then minimal runtime with only needed libs. |
| Set GOMEMLIMIT? | Yes when container memory is limited; ~85-90% of the limit, verified with load. |
| Lower GOGC? | Lower GOGC trades CPU for memory (more frequent GC); raise it to save CPU at the cost of memory. Decide with gctrace and a load test. |
| GOMAXPROCS? | Match CPU quota on older Go; default on container-aware versions. |
| pprof exposed? | Admin port, authenticated network only. |
| Health check hitting dependencies? | Readiness yes, liveness never. |

## Verification

- Container runs with memory limit; heap stays below it under 2x load (no OOMKill).
- CPU throttling measured (`container_cpu_cfs_throttled_seconds_total` or equivalent) and acceptable.
- `GOMEMLIMIT`/`GOGC` justified by gctrace + load test.
- Graceful shutdown drains within the deadline (test SIGTERM under load).
- Liveness does not depend on downstream services.
- `/version` returns the build commit; binary reproducible.
- pprof only on the admin port (test from outside: unreachable).
- Metrics/traces/logs present and correlated.
- Goroutine count stable under load (no leak).

## Common Mistakes

- No `GOMEMLIMIT` with a container memory limit -> OOMKilled.
- `GOMEMLIMIT` == container limit (no headroom for non-heap memory: stacks, runtime structures, mmap).
- `GOMAXPROCS` set to host CPUs when the container is CPU-limited.
- Tuning GOGC without measuring.
- Liveness probe hitting the database -> cascading restarts.
- No graceful shutdown; dropped requests on deploy.
- pprof on the public mux.
- No version endpoint; cannot tell what is deployed.
- Dynamic linking without the libs in the final image.
- Logging at Debug in production or Info in hot loops.
- Ignoring goroutine growth.

## Security Considerations

Run non-root with a read-only filesystem and no capabilities; never expose pprof or metrics publicly (they leak internals and profiles may contain secrets/PII). Profiles and heap dumps are sensitive - store them securely. The binary should not embed secrets; configuration comes from the environment/secret manager. Sign and verify artifacts, and keep the Go toolchain patched (the standard library receives security releases).

## Deliverables

- Reproducible build with version metadata and SBOM.
- Resource configuration (GOMAXPROCS/GOMEMLIMIT/GOGC) with justification.
- Health/readiness/shutdown implementation.
- Metrics, traces, logs, admin pprof endpoint.
- Load test results at 2x peak.
- Incident runbook with dump commands.

## Completion Criteria

- [ ] Reproducible static build with ldflags metadata and signature.
- [ ] Memory/CPU limits configured with GOMEMLIMIT and measured GC behaviour.
- [ ] No OOMKill or excessive throttling at 2x expected load.
- [ ] Liveness/readiness/startup semantically correct.
- [ ] Graceful shutdown tested.
- [ ] pprof admin-only; metrics and traces correlated.
- [ ] Version endpoint.
- [ ] Goroutines stable; pools bounded.
- [ ] Runbook covers dumps, profiling, and rollback.
