---
name: agent-observability
description: See what an agent did and why - step traces, token and tool telemetry, cost attribution, redaction, replay, and safety metrics.
license: MIT
metadata:
  halx:
    category: agent-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [ai, agents, observability, tracing, opentelemetry, cost, evals, replay, redaction]
    last_reviewed: "2026-12-17"
    references:
      - https://opentelemetry.io/docs/specs/semconv/gen-ai/
      - https://langfuse.com/docs
      - https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
---

# Agent Observability

## Mission and Scope

Make every agent run explainable after the fact: what it was asked, each model and tool step with latency/tokens/cost, what it approved or was denied, the final outcome, and an eval score - with sensitive data redacted and enough fidelity to replay a failure.

Logging alone is not enough; you need per-run structure (traces) and aggregates (metrics).

## When to Use

Use when:

- Shipping any agent to real users.
- Debugging "it did something weird / expensive / unsafe".
- Measuring success rates and cost per task.
- Setting alerts on agent behaviour.
- Adding subagents or multi-agent workflows (correlation across them).

When not to use:

- A single stateless model call (basic LLM logging suffices).
- Local experimentation where a debugger and a transcript are enough.

## Required Inputs

- Run/step/session identifiers and tenant/user scope.
- Tool inventory and which arguments are sensitive.
- Cost model per model and token class.
- Eval harness outputs.
- Retention and access policy for traces.

## What to Capture

```text
Run:      run_id, session_id, tenant/user (hashed), agent version, model versions,
          start/end, outcome (success/failure/blocked/escalated), cost, steps, eval score
Step:     step index, decision type (llm | tool | approval | handoff), start/end
LLM span: model, prompt template id/version, input/output token counts, cached tokens,
          latency, finish reason, schema-valid?, cost
Tool span: tool name, redacted arguments, duration, status/error class, result size
          (NOT the full result), approval id if required
Approval: who, what was shown, decision, timestamp, whether the action changed after approval
```

Do **not** capture by default: raw prompts/responses with user content, secrets, full tool outputs, PII. Store them only with consent, redaction, and retention.

## Workflow

### 1. Define the questions

```text
- Why did this run fail? (which step, which tool, which error)
- Why did it cost $4? (model calls, retries, context size)
- Did it take an unsafe action or get blocked?
- Is the success rate improving after a prompt change?
- Which tools are flaky?
```

Instrument for these questions, not for maximum data.

### 2. Structure the trace

One trace per run; spans per step; child spans for LLM and tool calls. Propagate `traceparent` (and run id) into tools, queues, and subagents. Use OpenTelemetry GenAI semantic conventions where they are stable and your own attributes otherwise - keep attribute names stable.

### 3. Redact by construction

- Classify tool arguments (path, command, recipient, body) and redact secrets/PII at the SDK boundary.
- Hash user identifiers; never log auth tokens or cookies.
- Truncate large payloads with a size marker and an artifact reference if needed.
- Access-control the trace backend; retention per policy.

### 4. Aggregate metrics

```text
task success rate, steps per task, tool error rate, approval rate, escalation rate,
unsafe-action blocks, p50/p95 duration, cost per task, tokens per task, cache hit rate,
model routing distribution
```

Alert on cost anomalies, error spikes, stuck runs, and denied-action surges.

### 5. Enable replay

Record enough to reproduce: model version, prompt template, tool responses (or deterministic fixtures), approvals. Replay in a sandbox for debugging - never re-execute side effects in production.

### 6. Connect to evals

Attach eval scores to runs; sample production runs into the golden set; compare before/after a change across the same slice. Traces without evals tell you what happened, not whether it was good.

### 7. Verify

Ask: "Can I explain the cost, latency, and failure of any run from telemetry alone?" Pick a real failed run and try. If not, add the missing span/attribute.

## Decision Guide

| Question | Rule |
| --- | --- |
| Log full prompts? | Only with consent, redaction, and retention; otherwise log template ids and hashes. |
| Sample traces? | Keep 100% of errors and a sample of successes; never sample away failures. |
| Which ids? | run_id everywhere, traceparent across services, tenant hashed. |
| Cost attribution? | Per run, per tool, per tenant/feature - not just total. |
| Alert on what? | SLO-impacting error rate, cost anomaly, stuck runs, unsafe-action blocks. |
| Replay or re-run? | Replay recorded responses for debugging; re-run only in a sandbox. |

## Verification

- Any given run can be reconstructed step by step from telemetry.
- Cost per run is attributable and matches billing within an error margin.
- No secrets/PII in sampled traces (scan).
- Failed runs are never sampled away.
- Alerts fire on a simulated cost spike and error spike.
- Subagent spans are linked to the parent run.
- Eval scores join to runs.

## Common Mistakes

- Logging only the final answer.
- No tool arguments (or full arguments with secrets).
- No correlation id across subagents/queues.
- Sampling that drops all failures.
- Cost not attributed, so optimization is blind.
- Trace backend open to everyone with prompt content.
- No eval link - you know what happened but not whether it was good.
- Unbounded retention of prompts with PII.
- Instrumentation that blocks or crashes the agent.

## Security Considerations

Traces are a secondary copy of everything the agent saw and did - treat them as sensitive by default: redaction at source, encryption, access control, retention limits. Tool arguments can contain credentials or customer data. Replay is a privileged capability (it can re-trigger tools if implemented carelessly) - sandbox it. Never ship telemetry to a third party without checking data-processing terms. Audit who can read traces.

## Deliverables

- Span schema and attribute conventions.
- Redaction rules and tested samples.
- Metrics dashboard and alerts.
- Cost attribution.
- Replay procedure.
- Eval linkage.

## Completion Criteria

- [ ] Run/step/LLM/tool/approval spans captured.
- [ ] Ids propagated across services and subagents.
- [ ] Redaction verified; no secrets/PII in traces.
- [ ] Cost and tokens attributed per run/tool.
- [ ] Failures always retained.
- [ ] Metrics and alerts actionable.
- [ ] Replay works in a sandbox.
- [ ] Eval scores attached.
- [ ] Backend access-controlled with retention policy.
