---
name: performance-investigation
description: Diagnose a performance problem with evidence - baseline, segment, localize the bottleneck, fix it, and prove the improvement.
license: MIT
metadata:
  halx:
    category: playbooks
    version: 0.1.0
    maturity: reviewed
    tags: [playbook, performance, latency, profiling, load-testing, capacity, regression]
    last_reviewed: "2026-12-16"
    references:
      - https://www.brendangregg.com/usemethod.html
      - https://sre.google/sre-book/monitoring-distributed-systems/
---

# Performance Investigation Playbook

## Purpose

Turn a vague complaint ("it's slow") into a measured bottleneck and a verified fix - without guessing, and without breaking correctness in the process.

## When to Use

Trigger when:

- An SLO breach (latency or saturation) persists.
- Users report slowness that metrics partly confirm.
- A regression followed a deploy, config change, dependency upgrade, or traffic growth.
- Cost or capacity problems need understanding.
- You need a performance baseline before a risky change.

When not to use:

- A single slow query - use `indexing-and-query-optimization` directly.
- A live outage - mitigate first (incident response), then investigate.
- No symptom and no hypothesis - do not go looking for something to optimize.

## Roles

| Role | Responsibility |
| --- | --- |
| Investigator | Owns the measurement loop and write-up |
| Service owner | Context, deployment access, prioritization |
| SRE | Dashboards, capacity, load testing, SLO impact |
| DBA | Query plans, locks, connection pools |
| Dependency owner | Upstream/third-party latency |

## Required Information

```text
- Precise symptom: which metric, which endpoint/operation, which users/tenants/region
- When it started (correlate with deploys, traffic, data volume, dependency changes)
- Baseline: p50/p95/p99 before, throughput, error rate
- Dashboard and trace links
- Load profile: RPS, concurrency, payload sizes, data volume
- Environment differences: staging vs production data volume
```

## Procedure

### 1. Define the symptom precisely

```text
Bad:  "checkout is slow"
Good: "GET /v1/checkout p99 went from 220 ms to 1.8 s starting 14:05 UTC,
       all regions, all tenants; error rate flat; DB CPU 95%."
```

If you cannot state it this way, you are not ready to optimize.

### 2. Establish the baseline

Measure now, with the same tooling you will use later: latency percentiles, throughput, error rate, resource use. Record the command and the numbers. Without a baseline you cannot prove an improvement.

### 3. Segment

Is it all requests or a subset?

- By endpoint/operation
- By tenant or customer (is one tenant hot?)
- By region/zone/instance
- By payload size or input shape
- By time (steady or spiky?)
- By version (canary vs stable)

Segmentation usually finds the culprit faster than profiling everything.

### 4. Localize with the right tool per layer

| Layer | Tool |
| --- | --- |
| Request path | Distributed traces (span duration breakdown) |
| App CPU | CPU profile (`go tool pprof`, flame graph) |
| App memory/GC | Heap profile, `GODEBUG=gctrace=1` |
| Locks | Mutex/block profile |
| Goroutines | Goroutine profile (leaks) |
| Database | `pg_stat_statements`, `EXPLAIN (ANALYZE, BUFFERS)`, locks, pool stats |
| Network | Latency between hops, TLS handshake, DNS, packet loss |
| Dependency | Its own dashboards; call it directly with a client |
| Queue | Lag, consumer time, visibility timeouts |
| Host | USE method: utilization, saturation, errors (CPU, memory, disk IOPS, network) |

Read the trace first: it tells you *which* layer to profile.

### 5. Form one hypothesis with a predicted measurement

```text
H5: Checkout spends 1.4 s waiting on the inventory service, which is
    saturated at its DB connection pool.
Prediction: inventory spans dominate the trace; pool wait time is high;
            inventory DB CPU is saturated.
```

### 6. Change one thing and re-measure

- Fix the bottleneck, not the code that looks ugly.
- Keep the change small, with the measurement repeated (`-count`, load test with enough duration).
- Use statistics (benchstat for microbenchmarks; percentiles with sample size for load tests) - not one run.
- If the prediction fails, revert and update the hypothesis; do not keep the change "because it feels faster".

### 7. Verify end to end

- Symptom metric improved (p99, throughput) under realistic load.
- No error-rate or correctness regression (full test suite).
- Resource usage did not shift the problem elsewhere (e.g. faster but 3x memory).
- Cost impact considered.

### 8. Prevent regression

- Benchmark/load test committed, with a threshold.
- Dashboard panel for the metric.
- Alert if the SLO is at risk.

### 9. Write it up

Symptom, evidence, hypothesis, change, before/after numbers, what did not work, follow-ups.

## Worked Example

```text
Symptom: p99 1.8 s on GET /checkout, DB CPU 95%.
Segment: all tenants, one endpoint, one region.
Trace: 1.5 s in inventory client; app CPU low.
DB stats: top query "SELECT ... FOR UPDATE" on inventory, 900 ms mean.
Plan: seq scan on inventory (missing index on (sku_id)).
Hypothesis H5 confirmed.
Fix: composite index CONCURRENTLY; pool wait drops; p99 260 ms.
Guard: EXPLAIN regression test + dashboard.
```

## Decision Points

| Decision | Rule |
| --- | --- |
| Optimize or scale? | Fix the bottleneck first; scaling hides it and costs money. |
| Which bottleneck? | The one on the critical path, measured - not the most interesting. |
| Rollback or tune? | If a change caused it, rollback is fastest; tune afterwards. |
| Load test production? | Only with safe traffic levels and coordination - not during peak. |
| Accept the latency? | Only with a written business decision and SLO update. |
| Micro- or macro-optimize? | Profile; if the function is 2% of the time, it is not the answer. |

## Safety Considerations

- Profiling and tracing add overhead - enable briefly, not permanently in a hot path.
- `EXPLAIN ANALYZE` executes the query: wrap writes in a rolled-back transaction or use a replica.
- Do not run load tests against production without limits and coordination - they can take it down.
- Optimizations that remove validation, locks, or bounds are security/correctness regressions - never trade those.
- Warm up caches consistently between measurements, or compare unfairly.
- Keep a baseline copy of the dataset for fair comparisons.

## Escalation

Escalate to the service owner when the fix requires a design change, to the DBA for lock/plan issues, to the dependency's team/vendor when the bottleneck is upstream, and to the IC if production is degraded during the investigation.

## Deliverables

- Precise symptom statement with baseline.
- Trace/profile/plan evidence identifying the bottleneck.
- The change with before/after measurements and statistical support.
- Regression guard.
- Write-up with rejected hypotheses.

## Completion Criteria

- [ ] Symptom quantified with a baseline.
- [ ] Segmentation eliminated the wrong layers.
- [ ] Bottleneck localized with evidence from the right tool.
- [ ] Hypothesis stated and tested (confirmed or refuted).
- [ ] One change at a time, re-measured.
- [ ] End-to-end metric improved under realistic load.
- [ ] No correctness/security regression.
- [ ] Regression guard committed.
- [ ] Findings documented.

## Follow-Up Actions

- Schedule a capacity review if growth caused it.
- Share the pattern with other teams.
- Re-check the metric in a week to confirm the improvement persists.

## Failure Modes and Anti-Patterns

- **Optimizing without a baseline** - no way to prove improvement.
- **Guessing** instead of profiling.
- **Optimizing a function that is 2% of the time.**
- **Benchmarking with `-race`, on a loaded laptop, or with a single run.**
- **Changing several things at once.**
- **Keeping a change because it "feels faster".**
- **Profiling only the app** while the database or a dependency is the bottleneck.
- **Load-testing production** without coordination.
- **Caching to hide a bad query** without an invalidation plan.
- **Reporting averages** instead of percentiles.
- **Removing validation or locks** to gain speed.

## Security Considerations

- Profiles, traces, and heap dumps can contain secrets, tokens, and PII: treat them as sensitive, do not commit them, and restrict access.
- Profiling endpoints (`pprof`) exposed publicly are an information leak and a DoS vector - admin-only.
- `EXPLAIN ANALYZE` executes the statement: wrap writes in a rolled-back transaction or use a replica.
- Load tests against production can cause an outage - coordinate, cap, and monitor.
- An optimization must never remove input validation, authorization checks, locks, or resource bounds.
- Benchmark environments often hold production data - protect them accordingly.
