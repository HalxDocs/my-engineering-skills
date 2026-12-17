---
name: agent-memory-systems
description: Give agents memory that helps - scoped stores with provenance and expiry, validated writes, retrieval budgets, poisoning defense, and privacy.
license: MIT
metadata:
  halx:
    category: agent-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [ai, agents, memory, retrieval, context-management, privacy, poisoning, compaction]
    last_reviewed: "2026-12-17"
    references:
      - https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
      - https://arxiv.org/abs/2309.02427
---

# Agent Memory Systems

## Mission and Scope

Decide what an agent remembers, where, for how long, and under what authority - so memory improves task success across steps and sessions without poisoning behaviour, leaking data, or growing without bound.

Memory is untrusted data with a retrieval cost. Treat it like user input, not like instructions.

## When to Use

Use when:

- An agent must continue a long task across context compaction or restarts.
- Personalization requires remembering user preferences across sessions.
- Repeated work would benefit from learned facts or past outcomes.
- You are debugging an agent that "remembers" something wrong or leaks between users.
- Designing multi-agent handoffs.

When not to use:

- A single short request - the context window is enough.
- The "memory" is really task state: use explicit files/checkpoints (`agent-engineering`).
- You cannot yet define retention or deletion - design those first.

## Required Inputs

- What must be remembered and why (a concrete user/task benefit).
- Lifetime: request, task, session, user, tenant, forever.
- Sensitivity and retention policy.
- Who can read/write: the model, the user, an admin, another agent.
- Storage options: context window, task files, relational DB, vector store, key-value.

## Memory Taxonomy

| Type | Example | Typical store | Lifetime |
| --- | --- | --- | --- |
| Working | Current plan, recent tool results | Context window | One turn/session |
| Task state | Progress, decisions, TODO list | Files/checkpoint | Task |
| Episodic | "Last week we migrated service X" | DB + summary | Weeks-months |
| Semantic | "The billing API uses Stripe" | Vector/relational | Until stale |
| Procedural | How to run the deploy | Skills/docs | Long |
| User profile | Preferences, corrections | DB per user | Policy-bound |
| Scratchpad | Intermediate notes | Files | Task |

Different types need different write authorities, scopes, and expiries - do not put everything in one vector store.

## Workflow

### 1. Start from the benefit

```markdown
- Remembering the user's language preference saves re-asking -> user-scoped, low sensitivity.
- Remembering past incident fixes helps future ones -> tenant-scoped, must be current.
- Remembering every tool result is just context bloat -> don't.
```

If you cannot name the benefit, do not store it.

### 2. Scope and isolate

Every memory has: `tenant_id`, `user_id` (or `agent_id`), `project/task`, `source`, `created_at`, `expires_at`, `sensitivity`. Retrieval filters by scope **from the authenticated identity**, never from content. Cross-user contamination is a data breach, not a bug.

### 3. Validate writes

Writes can come from the model - which makes them an injection sink. Rules:

- Only store validated facts extracted into a fixed schema, never raw instructions.
- Strip instructions: memory must not be able to grant tools, change permissions, or override policy.
- Deduplicate and cap size; reject empty/oversized content.
- Record provenance (which run, which source) and confidence.
- Prefer explicit user-confirmed memories for preferences; implicit ones get lower authority and expiry.
- Quarantine suspicious writes for review rather than storing them.

### 4. Retrieve with a budget

- Rank by relevance (embedding/BM25) + recency + importance, then cap tokens (e.g. 5-10 memories, 2k tokens).
- Cite memory in the prompt with its source and date so the model can weigh it.
- Never let retrieval results displace the system policy - order: policy, task, memory, untrusted content.
- Log which memories were retrieved for debugging and audit.

### 5. Compact deliberately

When the context grows, summarize into a checkpoint: done, verified, in progress, next step, gotchas, open questions. Keep artifacts (files, diffs) on disk. Summaries lose detail - preserve the exact identifiers and commands that matter in the task file.

### 6. Expire and delete

- TTL per type (episodic months, preferences policy-bound, task state at task end).
- Deletion must cover derived memories and vector indexes (`data-deletion-and-retention`).
- Review stale memories on a schedule; stale "facts" are worse than none.

### 7. Evaluate

Does memory improve task success, reduce repeated questions, avoid repeated mistakes? Measure with and without memory on representative tasks. Watch for hallucinated memories, stale facts, and cross-scope leaks. Memory that does not measurably help is cost and risk.

## Decision Guide

| Question | Rule |
| --- | --- |
| Context window or external store? | Current task: context/files. Across sessions: external store. |
| Vector or relational? | Exact keys (user, tenant, entity): relational. Fuzzy recall: vector, plus metadata filters. |
| Model-written or user-confirmed? | User-confirmed for authority; model-written with lower trust and expiry. |
| Summarize or keep raw? | Summarize for old context; keep raw artifacts on disk. |
| Share memory between agents? | Only with explicit scope and provenance - subagents should not silently inherit everything. |
| Forget how? | TTL, explicit delete, and tenant wipes tested. |

## Verification

- Memory is scoped per tenant/user and retrieval filters by identity (tested with two tenants).
- Injected content cannot write instructions that change permissions (canary test).
- Retrieved memory is cited with source and date.
- Token budget for memory enforced.
- TTL and deletion work, including vector index entries.
- No PII/secrets stored without policy; encryption at rest.
- Memory improves eval scores (measured), or it was removed.
- Stale entries reviewed.

## Common Mistakes

- Storing everything "just in case".
- Treating memory as trusted instructions.
- One global store for all users.
- No provenance or date.
- No expiry.
- Model-written memories accepted unvalidated.
- Memory retrieved without a budget, crowding out the task.
- Keeping the entire transcript as memory.
- Not deleting on request or on tenant offboarding.
- Memory that contradicts current code and is never refreshed.
- Subagents inheriting secrets/context they do not need.

## Security Considerations

Memory is a persistence mechanism for prompt injection: content the agent processes can be written and later re-read with authority. Mitigate with validated writes, instruction stripping, provenance, scoping, and treating memory as data. Encrypt at rest, minimize PII, enforce retention, and audit access. Deletion requests must reach every copy (including backups per policy). Memory shared across agents multiplies both usefulness and blast radius.

## Deliverables

- Memory requirements per type with the benefit.
- Scope schema and isolation rules.
- Write validation pipeline.
- Retrieval ranking and token budget.
- Compaction/checkpoint format.
- TTL and deletion procedures.
- Evaluation showing the effect.

## Completion Criteria

- [ ] Each memory type justified and scoped.
- [ ] Writes validated and stripped of instructions.
- [ ] Retrieval filtered by identity with provenance and a budget.
- [ ] Compaction preserves critical state.
- [ ] TTL and deletion implemented and tested.
- [ ] Privacy/encryption/retention addressed.
- [ ] Measured improvement, no cross-scope leakage, no poisoning.
