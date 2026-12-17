---
name: observability-and-telemetry
description: Instrument systems to answer real questions - metrics, logs, traces, OpenTelemetry, sampling, cardinality, and correlation.
license: MIT
metadata:
  halx:
    category: observability
    version: 0.1.0
    maturity: reviewed
    tags: [observability, metrics, logging, tracing, opentelemetry, cardinality, sampling, dashboards]
    last_reviewed: "2026-12-16"
    references:
      - https://opentelemetry.io/docs/
      - https://sre.google/sre-book/monitoring-distributed-systems/
      - https://www.brendangregg.com/usemethod.html
---

# Observability and Telemetry

## Mission and Scope

Instrument a system so that an engineer can answer, during an incident, *what is broken, for whom, since when, and why* - using metrics, structured logs, traces, and profiles with bounded cost and no sensitive data.

Observability is not "having dashboards". It is the ability to ask new questions about production without shipping new code.

## When to Use

Use when:

- Building or operating a service and setting up its telemetry.
- Debugging something you cannot reproduce locally.
- Telemetry cost is growing (cardinality, log volume).
- Designing alerting, dashboards, or SLO measurement.
- Adding OpenTelemetry to a codebase.

When not to use:

- The question is purely about local code behaviour - use a debugger/profile.
- You need a log aggregation product decision - start here for the signal design, then the platform skill.

## Required Inputs

- Critical user journeys and failure modes to observe.
- Existing telemetry stack and budget.
- Data classification (what must never be logged).
- Service topology and correlation strategy.
- Retention requirements (debugging vs audit).

## Signals and Their Jobs

| Signal | Strength | Cost | Use |
| --- | --- | --- | --- |
| Metrics | Cheap aggregates, alerting, trend | Cardinality-bound | Rates, errors, latency histograms, saturation |
| Logs | Detail, arbitrary events | Volume, sensitive data | Errors with context, audit, debugging specifics |
| Traces | Causality, per-request breakdown | Sampling, storage | "Where did this request spend 2.3 s?" |
| Profiles | Code-level CPU/memory | Overhead | "Which function is hot?" |
| Events/deploys | Context | Low | Correlate changes with symptoms |

None replaces another: metrics tell you *that* something is wrong, traces tell you *where*, logs tell you *why*, profiles tell you *what to fix*.

## Workflow

### 1. Start from questions

```markdown
- Is checkout failing more than usual, and for which tenants?
- Where does a slow request spend its time (DB? downstream? GC?)
- What changed at 10:03 (deploy? config? traffic?)
- Did the fix actually reduce errors?
```

Design telemetry to answer these. Delete telemetry that answers nothing.

### 2. Instrument with OpenTelemetry

```text
resource: service.name, service.version, deployment.environment, cloud.region, k8s.*
span:     name (operation), kind (server/client/producer/consumer),
          attributes (semantic conventions: http.request.method, http.response.status_code,
          db.system, db.operation.name, messaging.system),
          status (error vs unset), events (exceptions), links
```

Use the official SDK and semantic conventions. Propagate context (`traceparent`, baggage carefully) across HTTP, gRPC, queues. Auto-instrumentation for frameworks, manual spans around your own operations and external calls.

### 3. Metrics: RED and USE

- Services: Rate, Errors, Duration (histogram, not average).
- Resources: Utilization, Saturation, Errors (CPU, memory, disk, connections).
- Name with units and a stable namespace: `http_server_request_duration_seconds`.
- Prefer histograms (p50/p95/p99) over averages; beware of aggregating percentiles across instances (use histogram aggregation).
- SLI recording rules for SLOs.

### 4. Cardinality discipline

Every label combination is a time series.

```text
BAD:  http_requests_total{path="/orders/12345", user_id="u-9", ...}
GOOD: http_requests_total{route="/orders/{id}", method="GET", status="200"}
```

Rules: never put unbounded values (user id, order id, raw URL, error message, email) in metric labels; keep the top-N method/route/status; push high-cardinality detail into traces/logs. Cardinality explosions are the most common observability cost incident.

### 5. Structured logs

```json
{"time":"2026-12-16T10:00:00Z","level":"ERROR","msg":"charge failed",
 "service":"billing","trace_id":"...","span_id":"...","order_id":"0192...",
 "error":"provider timeout","attempt":2}
```

Rules: JSON in production; stable field names; log the operation plus ids, never secrets/PII/full bodies; error logs at boundaries (not at every layer); sample or aggregate high-volume debug events; include the trace id so logs join traces.

### 6. Tracing strategy

- Head sampling (e.g. 5-10%) plus always-sample errors and slow requests (tail sampling at the Collector if available).
- Keep span attributes low-cardinality except ids you need to correlate.
- Trace every hop: client -> gateway -> service -> DB/queue.
- Correlate logs to traces (`trace_id` in logs, exemplars in histograms).
- Watch sampling bias: if you only sample fast requests you will never see the problem.

### 7. Dashboards that get used

```text
Service overview: SLI/SLO, error rate, latency p50/p95/p99, traffic, saturation,
                  deploy markers, dependency health.
Per-investigation: one dashboard for the current incident, not 40 generic ones.
```

Each panel answers a question; each dashboard has an owner. Delete unused dashboards.

### 8. Control cost

- Metrics: cardinality budget per service, drop/aggregate, retention tiers.
- Logs: level control, sampling, structured-only, shorter retention for debug, longer for audit.
- Traces: sampling, tail-based keep-errors-and-slow, shorter retention.
- Review monthly: cost per signal vs value.

### 9. Keep telemetry from breaking the system

- Asynchronous exporters with bounded queues; drop debug data first under pressure.
- Telemetry backend outage must not affect the service (fire and forget, timeouts, circuit breaker).
- Monitor the pipeline itself (collector drops, export failures).
- Overhead measured (CPU/memory of instrumentation).

### 10. Privacy and security

- Never log secrets, tokens, passwords, cookies, card data, or full request bodies.
- Redact PII at the SDK/collector level, not by hoping.
- Tenant id is a label for isolation-aware debugging - but it must not enable cross-tenant data exposure in the observability UI; enforce access control there too.
- Retention and deletion per policy; traces and logs are often forgotten data stores.
- Protect the telemetry pipeline (collectors are privileged and receive everything).

## Decision Guide

| Question | Signal |
| --- | --- |
| Is it broken right now? | Metrics + burn-rate alert |
| Where is the latency? | Trace (span durations) |
| Why did this request fail? | Logs joined by trace id, span events |
| Which tenant/client is affected? | Bounded labels + traces (not metric labels if unbounded) |
| Memory/CPU regression? | Profiles + heap metrics |
| Did the deploy cause it? | Deploy markers on dashboards, compare traces before/after |
| Cost too high? | Cardinality audit, log volume audit, sampling |

## Verification

- Five real incident questions can be answered from existing telemetry (game day).
- Every request has a trace id that appears in logs.
- Metric cardinality measured and bounded.
- No secrets/PII found by a scan of sample telemetry.
- Backend outage simulated: service unaffected, telemetry buffered/dropped cleanly.
- Dashboards reviewed with an on-call engineer.
- Sampling keeps errors and slow requests.
- Instrumentation overhead measured.

## Common Mistakes

- **High-cardinality labels** (user id, URL with ids, error strings).
- **Average latency only.**
- **Unstructured logs** or logs without correlation ids.
- **Logging at every layer**, duplicating errors.
- **Logging request bodies and headers** with secrets.
- **Tracing without propagation** across queues/services.
- **Head sampling only** that drops all errors.
- **Dashboards nobody uses**; no deploy markers.
- **No alert on telemetry pipeline failure.**
- **Instrumentation that blocks or crashes the app.**
- **Retention forever** for debug data.
- **Metrics as the only signal** - no way to explain a spike.

## Security Considerations

Telemetry is a secondary copy of everything: treat it as sensitive data. Redact at source, encrypt in transit and at rest, access-control the backend, and set retention. The telemetry pipeline has broad read access to the system - secure it like production. Audit who can query traces/logs, especially multi-tenant data.

## Deliverables

- Instrumentation plan per service (metrics, logs, traces, resources).
- Semantic-convention-compliant spans and stable log schema.
- Cardinality and retention budgets.
- Service dashboards with deploy markers.
- Correlation strategy (trace id everywhere).
- Telemetry pipeline with resilience and self-monitoring.

## Completion Criteria

- [ ] Critical journeys observable end to end.
- [ ] RED/USE metrics with histograms and bounded labels.
- [ ] Structured logs with correlation ids and no sensitive data.
- [ ] Distributed tracing propagated across all hops with sensible sampling.
- [ ] Dashboards answer real questions and have owners.
- [ ] Cardinality/volume/cost measured and controlled.
- [ ] Telemetry failure does not affect the service.
- [ ] Retention and access control defined.
- [ ] Game-day verification that an injected fault is diagnosable.
