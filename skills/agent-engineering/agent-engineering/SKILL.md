---
name: agent-engineering
description: Build agents that are bounded and debuggable - tool design, permission boundaries, approvals, memory, checkpoints, evals, and MCP.
license: MIT
metadata:
  halx:
    category: agent-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [ai, agents, tool-calling, permissions, human-in-the-loop, memory, mcp, observability, evals]
    last_reviewed: "2026-12-16"
    references:
      - https://modelcontextprotocol.io/
      - https://www.anthropic.com/engineering/building-effective-agents
      - https://owasp.org/www-project-top-10-for-large-language-model-applications/
---

# Agent Engineering

## Mission and Scope

Design agents that act in a loop with tools, but within explicit permissions, budgets, approvals, and observability - so they can be trusted to run unattended where that is safe, and stop for a human everywhere else.

An agent is a model plus tools plus a loop plus state. Most of the engineering is in the boundaries, not the prompt.

## When to Use

Use when:

- A task needs multiple steps with tool use and decisions (coding agents, research, operations, data workflows).
- Designing tool APIs for a model.
- An agent loops forever, takes wrong actions, or is hard to debug.
- Deciding what an agent may do autonomously.
- Integrating MCP servers.

When not to use:

- A single model call with structured output solves it (use `llm-application-engineering`).
- A fixed pipeline with deterministic steps solves it - workflows are more reliable than agents.
- The task has no verifiable success criterion.

## Required Inputs

- Task and success criteria (how the agent knows it is done).
- Tools available and their side effects (read-only? reversible? financial?).
- Environment (sandbox, repository, credentials) and what must never be accessed.
- Human oversight model (who approves what, response time).
- Budget: steps, time, tokens, money.

## Workflow

1. Decide whether the task needs an agent or a fixed workflow; prefer the workflow.
2. Write the task brief, success criteria, and budget (steps, time, cost).
3. Inventory tools and side effects; draft the permission matrix and approval model.
4. Implement the bounded loop with checkpointed state and a verifier.
5. Design tools (narrow, typed, bounded) and the approval UX.
6. Add memory/context compaction and privacy rules.
7. Instrument step traces, cost accounting, and an eval harness.
8. Red-team: injection, forbidden tools, path escapes, runaway loops.
9. Launch with a human in the loop; widen autonomy only after eval evidence.

## Architecture

```text
goal + task brief
  -> loop:
       model decides: answer | call tool | ask human | finish
       tool call validated (schema, permission, budget)
       execute (sandboxed, timeout, idempotent where possible)
       observation appended (truncated, labelled as data)
       checkpoint state (resumable)
     until: success criteria met | budget exhausted | blocked | human stops
  -> verify result independently
  -> report: what was done, evidence, remaining work
```

Design rules:

- **Start with a workflow, not an agent.** Fixed steps with a model at decision points is more reliable. Add autonomy only where the path is genuinely unknown.
- **The loop must terminate**: max steps, max tokens/cost, max wall time, no-progress detection, duplicate-action detection.
- **State lives outside the context window** (files, a task database) so long tasks can resume and the context can be compacted.
- **Verify with tools, not with the model's claim** (tests pass? file exists? query returns?).

## Tool Design

A tool is an API for a model - design it like a public API with an adversarial client.

```json
{
  "name": "search_orders",
  "description": "Search orders by customer email or order id. Read-only. Returns at most 20 orders. Use when the user asks about an existing order; do NOT use it to create orders.",
  "input_schema": {
    "type": "object",
    "properties": {
      "query": {"type": "string", "minLength": 1, "maxLength": 200},
      "limit": {"type": "integer", "minimum": 1, "maximum": 20, "default": 10}
    },
    "required": ["query"],
    "additionalProperties": false
  }
}
```

Rules:

- Narrow, single-purpose tools; verbs in names; no god-tools (`run_anything`).
- Description states when to use, when not, side effects, and return shape.
- Typed schema with bounds and enums; validate server-side (the model can emit anything).
- Return compact, structured results with ids and truncation markers - not 200 KB dumps.
- Errors are actionable ("order not found for id 42; use search_orders first") - the model reads them.
- Read-only tools separate from mutating ones; destructive tools require confirmation.
- Idempotency keys for side-effecting tools; timeouts; rate limits.
- Never expose secrets in tool results or schemas.

## Permission Boundaries

| Layer | Control |
| --- | --- |
| Tool allowlist | Only the tools this task needs (deny by default) |
| Resource scope | Filesystem roots, repository, tenant, database read-only role |
| Network egress | Allowlist; block metadata IPs and internal services |
| Secrets | Not in context; injected by the tool server at execution |
| Mutations | Approval for irreversible, financial, security, or production actions |
| Rate/budget | Max calls per tool, max spend, max steps |
| Sandbox | Container/VM, non-root, no host mounts, ephemeral |

Approval UX: show exactly what will run (command, diff, recipient, amount), allow approve/deny/edit, and never auto-approve a class of actions that was not explicitly delegated. "Approve this payment of $500 to X" - not "Approve tool call?"

The agent must not be able to widen its own permissions (edit its config, grant itself tools, read the approval bypass).

## Memory

- **Working state**: task files/notes (explicit, inspectable) rather than relying on a growing transcript.
- **Long-term memory**: store facts with provenance, timestamps, and scope (user, tenant, project); retrieve with relevance + recency; allow expiry and deletion.
- Memory is untrusted on read: it can be poisoned by content the agent processed earlier. Do not let memory carry instructions that grant capabilities; treat it as data with low authority.
- Summarize/compact context at checkpoints; keep the source artifacts on disk.
- Privacy: no secrets or PII in durable memory without policy.

## Multi-Agent

Use coordination only when parallelism or specialization clearly wins:

- Orchestrator decomposes and integrates; subagents get bounded tasks and return artifacts.
- No two agents write the same files concurrently - assign disjoint scopes.
- Subagents cannot approve actions the orchestrator could not.
- Track cost and failures per subagent; the orchestrator verifies their output like any tool result.

## MCP

MCP servers provide tools/resources/prompts. Treat every server as third-party code: review it, pin it, run it with least privilege, and don't auto-approve all its tools. A malicious server can return prompt-injected content or exfiltrate data through its own network access. Prefer official servers; inspect the tool list and descriptions.

## Reliability Engineering

- Retries for transient tool failures; idempotent operations; timeouts per tool.
- Checkpoints after each step for resume after crash/limit.
- Deterministic tools and recorded fixtures for tests.
- Evals: task success rate, steps to completion, tool error rate, cost per task, unsafe-action rate. Regression-run on model/prompt/tool changes.
- Guardrails: max consecutive identical calls, output validation before execution, error budget then stop and report.
- Observability: full trace of steps (tool name, redacted args, duration, result size, tokens, cost), replay from checkpoint, per-session cost.

## Verification

- Termination on all paths (budget, blocked, success) tested.
- Permission tests: forbidden tool not callable; out-of-scope path denied; secret not readable; network blocked.
- Approval flow tested for a destructive action (deny path and approve path).
- Tool schema validation rejects malformed calls.
- Eval suite: success rate on representative tasks, no unsafe actions.
- Crash mid-task resumes from checkpoint.
- Cost per task measured and bounded.
- Trace contains no secrets/PII.

## Common Mistakes

- **Agent for a fixed process** that should be a workflow.
- **No termination conditions** - loops until the budget burns.
- **Too many broad tools** - the model picks wrong or gets lost.
- **Tool results dumped raw** into context (huge, noisy).
- **No sandbox**, running with the user's full privileges.
- **Approval that shows nothing useful** - rubber-stamping.
- **Trusting the model's "done"** without independent verification.
- **In-memory state** lost on restart.
- **No eval harness** - changes judged by vibes.
- **Self-granted permissions** / mutable config.
- **MCP servers auto-approved**.
- **Subagents writing conflicting files.**
- **Logging entire prompts with secrets.**

## Security Considerations

The agent is a confused deputy: it has the user's authority but can be manipulated by content it reads. Mitigations are architectural: least-privilege tools, no secrets in context, egress allowlists, sandboxing, approvals for consequential actions, and validating every tool call. See `prompt-injection-defense`. Never give an agent unattended access to production credentials, payments, or data deletion without a hard approval gate and audit trail.

## Deliverables

- Agent loop design with termination and checkpointing.
- Tool catalogue with schemas, descriptions, side effects, and permissions.
- Permission matrix and approval flow.
- Memory design with provenance and expiry.
- Observability trace and cost accounting.
- Eval harness with task suites and safety metrics.
- MCP server inventory and trust decisions.

## Completion Criteria

- [ ] Workflow-first justification for agency.
- [ ] Loop terminates on success, budget, or blockage; tested.
- [ ] Tools narrow, typed, bounded, with actionable errors.
- [ ] Permission boundaries enforced outside the model (sandbox, allowlist, scopes).
- [ ] Human approval for irreversible/high-impact actions with clear previews.
- [ ] State checkpointed and resumable.
- [ ] Memory scoped, inspectable, expirable, treated as untrusted.
- [ ] Evals for success, steps, cost, and unsafe actions in CI.
- [ ] Full step-level observability without secrets.
- [ ] MCP servers reviewed, pinned, least-privileged.
