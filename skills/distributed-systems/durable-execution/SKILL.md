---
name: durable-execution
description: Run long multi-step processes reliably - deterministic workflows, retried activities, durable timers, signals, compensation, versioning, and replay tests.
license: MIT
metadata:
  halx:
    category: distributed-systems
    version: 0.1.0
    maturity: reviewed
    tags: [distributed-systems, durable-execution, workflows, temporal, orchestration, saga, determinism]
    last_reviewed: "2026-12-17"
    references:
      - https://docs.temporal.io/
      - https://temporal.io/blog/what-is-durable-execution
      - https://docs.restate.dev/
---

# Durable Execution

## Mission and Scope

Implement long-running, multi-step processes (order fulfilment, provisioning, onboarding, payment flows, data sync) so they survive process crashes, deploys, timeouts, and weeks-long waits - by persisting execution state and replaying it deterministically.

Engines: Temporal, Cadence, Restate, DBOS, or a deliberately designed state machine in your database. The principles are engine-independent; the API details are not.

## When to Use

Use when:

- A process has multiple steps with external side effects and must complete or compensate reliably.
- Steps involve waits (human approval, days-long timers, polling a third party).
- A crash mid-process must resume, not restart or lose work.
- You need visibility into where each instance is.

When not to use:

- A single request/response (`go-http-services`).
- Fire-and-forget jobs with independent retries (`go-worker-queues`).
- Short in-memory loops with no external state.
- You have not modelled the state machine - a workflow engine does not replace thinking.

## Required Inputs

- Process definition: steps, decisions, waits, compensations, terminal states.
- Side effects per step and their idempotency.
- Retry/timeout policy per step.
- Human interaction points (approvals, corrections).
- Engine choice and operational ownership.
- Payload data classification (workflow history stores payloads).

## Model

```text
Workflow  = deterministic code + persisted event history (the source of truth)
Activity  = a side effect (DB, HTTP, email, file) with retries/timeouts/heartbeats
Replay    = on recovery, the workflow function re-executes and reads history instead
            of redoing completed activities
Timer     = durable wait ("sleep 7 days") that survives restarts
Signal    = external event delivered into a running workflow
Query     = read-only view of workflow state
Update    = validated mutating request with a result
Child     = sub-workflow
History   = append-only log; grows with steps (continue-as-new when large)
```

The determinism rule: workflow code must produce the same sequence of commands on replay. No wall clock, randomness, network, or global mutable state inside workflow code - use the engine's clock, activities, and deterministic helpers.

## Workflow

### 1. Decide whether durable execution is the right tool

| Need | Better fit |
| --- | --- |
| Simple retry of one job | Queue + retries |
| State machine with a few states, no long waits | DB row + status column + worker |
| Many steps, long waits, compensation, human input, audit of each step | Durable execution engine |

If a DB state machine suffices, it is simpler to operate. Choose the engine when replay, timers, and signals would otherwise be hand-built.

### 2. Model the process

```text
OrderFulfilment(orderId):
  reserve inventory        (activity, compensate: release)
  authorize payment        (activity, compensate: void)
  await warehouse pick     (signal or polling activity, days)
  capture payment          (activity, compensate: refund)
  ship                     (activity)
  notify                   (activity, non-critical)
  -> Completed | Failed(compensated) | NeedsHumanReview
```

Every non-compensable step (ship, email) goes after the commit point. Before it, failures compensate; after it, failures retry or escalate.

### 3. Put side effects only in activities

Activity contract:

```text
- Idempotent by key (workflow id + step id + attempt-safe operation)
- Explicit StartToCloseTimeout and ScheduleToCloseTimeout
- Retry policy: max attempts, backoff coefficient, non-retryable error types
- Heartbeat for long-running work (detects stuck workers)
- Small payloads: store large artifacts externally and pass references
```

Retry non-idempotent activities without an idempotency key and you will duplicate effects on retry.

### 4. Handle failure deliberately

- Per-activity retry with classification (transient vs permanent; see `go-errors`).
- Workflow-level failure -> compensation saga (`distributed-transactions-and-sagas`).
- Compensation failures -> a `NeedsHumanReview` state with full context and a queue, never silent.
- Timeouts at every level (activity, workflow execution, schedule-to-start).
- Duplicate signals / activities: idempotent handlers.

### 5. External interaction

- Signals for webhooks/user actions - validate and authorize before signalling (the signal itself is untrusted input).
- Queries for status dashboards.
- Updates for validated mutations.
- Human tasks: an explicit activity that waits for an approval signal with a timeout and escalation.

### 6. Versioning while instances are running

Old workflows replay with old code paths. Strategies:

- `workflow.GetVersion` / patching to branch behaviour.
- Add new activities instead of changing existing ones' semantics.
- `continue-as-new` to start a fresh history with the new code after a checkpoint.
- Keep old activity code deployable until all old instances finish (or route by task queue version).

Test with a replay of real histories before deploying workflow changes - an engine's replay test suite is the equivalent of a regression test.

### 7. Test

- Unit test the workflow logic with the engine's test environment (time skipping).
- Replay test against captured production histories.
- Failure injection: activity failure, timeout, worker crash mid-step, duplicate signal.
- Assert terminal states and compensation correctness.

### 8. Operate

Monitor: workflow task backlog and latency, activity failures by type, stuck workflows (open longer than expected), worker health, history size, pending signals, human-review queue, task queue versioning during deploys.

Alarms on backlog growth and on workflows exceeding their expected duration. Visibility search for stuck instances.

## Decision Guide

| Question | Rule |
| --- | --- |
| Engine or DB state machine? | Use the engine when you need timers, signals, replay, and compensation without building them. |
| Workflow payload? | Small, versioned, no secrets; store blobs elsewhere by reference. |
| Activity retry? | Default bounded retry; non-retryable errors immediately; no infinite retries. |
| Signal or polling? | Signals for push events; polling activities only when the source has no push and with bounded frequency. |
| Compensate or forward-fix? | Compensate before the commit point; forward-fix after it. |
| Versioning? | Patch/version APIs + replay tests; continue-as-new for long histories. |
| Human approval? | An explicit activity/signal with timeout and escalation. |
| Task queue per service? | Yes, isolates workers and deploy versions. |

## Verification

- Replay test on real histories passes after a code change.
- Crash the worker mid-activity: the workflow resumes without duplicate effects (idempotency test).
- Duplicate signal: one effect.
- Activity retries: transient retried, permanent not.
- Compensation runs on failure and failures in compensation reach the human queue.
- Timer survives a worker restart (durable sleep test).
- History size bounded with continue-as-new.
- Metrics/alerts for backlog and stuck workflows.
- Payloads contain no secrets; retention configured.

## Common Mistakes

- Calling `time.Now()`, random, or network in workflow code (breaks replay nondeterministically).
- Doing DB/HTTP calls directly in the workflow instead of activities.
- Activity without a timeout (stuck forever).
- Retrying non-idempotent activities.
- Infinite retries on a permanent error.
- Huge payloads in workflow inputs/history.
- Changing workflow code without versioning or replay tests.
- Assuming `workflow.Sleep` uses wall-clock (it uses engine time; good).
- Using the engine as a message queue for high-volume events.
- Compensation that is not idempotent or not tested.
- No human-review path for stuck processes.
- Not pinning the SDK/engine version.

## Security Considerations

Workflow inputs, outputs, and history are persisted and replayed: treat them as sensitive data - minimize PII, encrypt at rest, set retention, restrict namespace access. Signals and updates come from outside: authenticate and authorize them before they mutate state. Workers hold credentials: least privilege, separate namespaces/queues per environment/tenant where needed. Replay logs may contain payloads - protect access. Do not put secrets in workflow arguments; pass references to a secret manager.

## Deliverables

- Process model with states, activities, compensations, commit point.
- Activity contracts (idempotency, timeouts, retry policy).
- Workflow code with deterministic logic and versioning strategy.
- Human-interaction design (signals/updates/approvals).
- Test suite: unit with time skipping, replay, failure injection.
- Operational dashboards and stuck-workflow runbook.

## Completion Criteria

- [ ] Durable-execution need justified vs a simpler state machine.
- [ ] Process modelled with compensation and commit point.
- [ ] Side effects only in idempotent activities with timeouts and retry classes.
- [ ] Determinism respected (no clock/random/network in workflow).
- [ ] Signals/updates validated and authorized.
- [ ] Versioning strategy plus replay tests.
- [ ] Failure injection covers crash, duplicate, timeout, compensation failure.
- [ ] Human-review path for stuck instances.
- [ ] Backlog/health metrics and alerts.
- [ ] Payload privacy and retention addressed.
