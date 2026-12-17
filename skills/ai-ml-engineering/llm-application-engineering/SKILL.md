---
name: llm-application-engineering
description: Build LLM features that are reliable and evaluated - structured output, RAG, guardrails, caching, cost, and regression tests.
license: MIT
metadata:
  halx:
    category: ai-ml-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [ai, llm, rag, structured-output, evals, embeddings, vector-search, cost, latency]
    last_reviewed: "2026-12-16"
    references:
      - https://platform.openai.com/docs/guides/structured-outputs
      - https://docs.anthropic.com/en/docs/build-with-claude
      - https://www.promptingguide.ai/
---

# LLM Application Engineering

## Mission and Scope

Build features backed by large language models that behave predictably in production: typed outputs, grounded retrieval, guardrails, bounded cost and latency, evaluation sets that catch regressions, and privacy-respecting observability.

This is application engineering around a probabilistic component - not model training.

## When to Use

Use when:

- Adding a model call to a product (summarization, extraction, classification, chat, RAG, code assistance).
- A prompt "works in the playground" but fails in production.
- Evaluating a model or prompt change.
- Estimating or reducing token cost/latency.

When not to use:

- A deterministic rule, regex, or search would solve it - use that first.
- Training or fine-tuning models (different discipline).

## Required Inputs

- User task and success criteria (what does "good" mean, measurably?).
- Failure tolerance (this is extraction of money data vs a brainstorming aid).
- Latency/cost budget.
- Data classification (PII, secrets, tenant data) and provider data-retention terms.
- The evaluation set or a plan to build one.

## Architecture Sketch

```text
request -> validate input -> assemble context (system, task, retrieved docs, history)
        -> guardrail (input) -> model call (timeout, retry, fallback)
        -> validate output (schema, policy) -> guardrail (output)
        -> post-process / persist -> respond (stream where UX benefits)
        -> log trace (tokens, latency, model, cost; no raw PII) -> feedback loop
```

Long-running work: queue the job, stream status, return an artifact - do not hold HTTP requests for minutes.

## Workflow

### 1. Decide whether an LLM is the right tool

Use a model for fuzzy language tasks (understanding, generation, classification with nuance). Use deterministic code for validation, math, authorization, money, and anything that must be exact. Best systems combine both: the model proposes, code disposes.

### 2. Define the task contract

```markdown
Input: support ticket text (<= 2000 chars)
Output: {category: enum, urgency: 1-5, needs_human: bool, summary: string <= 200}
Quality: >= 95% category agreement with human labels on the eval set
Failure: on invalid output, retry once, else fall back to needs_human=true
```

### 3. Model and prompt selection

- Choose the smallest model that meets the quality bar on your eval set; route easy vs hard tasks if needed.
- Pin model versions; treat upgrades as changes requiring evaluation.
- Prompt structure: role/task, constraints, input delimited clearly, output format, examples (few-shot) with edge cases, and refusal guidance.
- Keep the prompt in version control, with an id and changelog.

### 4. Structured output - always validate

```text
Prefer: provider structured outputs / JSON schema / tool calling.
Then:  parse with a strict schema (reject unknown fields), validate enums and bounds.
Never: trust the model's JSON because it "usually" returns valid JSON.
```

Repair loop: at most one re-ask with the validation error; then fail closed (fallback path, human review). Log validation failures as a quality signal.

### 5. Retrieval-augmented generation (RAG)

```text
ingest -> clean -> chunk (400-800 tokens with overlap, preserve headings/metadata)
       -> embed -> store (vector + metadata) 
query  -> embed -> hybrid search (BM25 + vector) -> filter (tenant, ACL!) -> rerank
       -> assemble context with citations -> generate -> cite sources
```

Rules:

- Filter by tenant/ACL **before** retrieval results reach the model - retrieval is an authorization boundary.
- Hybrid search beats pure vector search for exact terms/IDs.
- Reranking improves precision cheaply compared with stuffing more chunks.
- Context assembly: deduplicate, order by relevance, include source ids for citations, cap tokens.
- Handle "no results" honestly - do not let the model invent an answer.
- Freshness: incremental indexing, deletions must propagate (deleted docs must stop appearing).
- Evaluate retrieval separately (recall@k) from generation.

### 6. Evaluations (the core discipline)

```text
Golden set: 50-300 examples from real usage, covering typical, edge, adversarial, and empty.
Assertions: exact schema, allowed enums, factual checks against retrieved context,
            no PII leaked, refusal where required.
LLM-as-judge: for subjective dimensions - calibrate against human labels, watch position/
              verbosity bias, keep the judge prompt versioned. Never the only signal.
Metrics:     task pass rate, schema validity, hallucination rate (unsupported claims),
             latency p50/p95, cost per request, refusal rate.
Regression:  run on every prompt/model/retriever change; block on thresholds.
```

Build eval sets from real failures; grow them with every incident. Track them in the repo with the prompt.

### 7. Reliability engineering

- Timeouts per call; retries with backoff only for transient errors; idempotent side effects.
- Fallback: cheaper/safer model, cached answer, or human handoff.
- Circuit breaker when the provider degrades.
- Streaming for UX with partial-output validation caveats.
- Cache: exact-match prompt cache (hash of full request) with TTL; semantic caches are risky (wrong answers) - require high similarity and invalidation.
- Determinism: temperature 0 reduces but does not guarantee reproducibility; design for variance.
- Token limits: truncate inputs deliberately (prioritize the beginning/end), summarize long history, bound output with `max_tokens`.

### 8. Cost and latency

- Token accounting per feature (input, output, cached).
- Prompt caching for long stable prefixes (system prompt, documents).
- Batch where latency is not user-facing.
- Stream to improve perceived latency.
- Measure p95 end-to-end, not just the model call.
- Budget per tenant, alert on anomalies.

### 9. Guardrails and safety

- Input: size limits, PII redaction where required, injection screening (see `prompt-injection-defense`).
- Output: schema, allowlist for actions, moderation where content is user-facing, citation checks for factual claims.
- High-stakes outputs: human review, confidence thresholds, never auto-execute irreversible actions.
- Tenant isolation at every layer (context assembly, caches, logs).

### 10. Observability and privacy

Trace: model, prompt version, token counts, latency, cost, validation result, retrieval ids, and a request id - not raw user text by default. Store raw prompts/responses only with consent, redaction, retention policy, and access control. Alert on error rate, schema-invalid rate, latency, and cost.

## Decision Guide

| Question | Rule |
| --- | --- |
| LLM or rules? | Exact/deterministic -> code. Language/ambiguous -> model with validation. |
| Which model? | Smallest passing the eval set; route by difficulty. |
| Free text or structured? | Structured for anything consumed by code. |
| RAG or long context? | RAG for large/dynamic corpora and access control; long context for a bounded, trusted document set. |
| Fine-tune? | Only after prompting + RAG + evals plateau and you have data. |
| Streaming? | For chat/long generation UX; validate before acting on it. |
| Cache? | Exact-match with TTL; semantic only with strict thresholds and invalidation. |
| LLM-as-judge? | For subjective dimensions, calibrated and versioned - not for pass/fail alone. |

## Verification

- Eval suite passes at the agreed threshold and runs in CI for prompt changes.
- Schema-invalid output rate measured and low; fallback path tested.
- Retrieval recall measured; tenant filter tested with a cross-tenant query.
- Inject provider latency/errors: fallback and circuit breaker behave.
- Cost per request and p95 latency within budget.
- No PII/secrets in logs (scan a sample).
- Guardrails tested with adversarial inputs.
- Deletion of user data covers indexes, caches, and traces.

## Common Mistakes

- Parsing free text with regex instead of requiring structured output.
- Not validating model output (trusting enums, numbers, SQL, URLs).
- No eval set - "looks good" as the quality gate.
- Evals written by the same person who wrote the prompt, on cherry-picked examples.
- RAG without ACL filtering (cross-tenant leak) or without citation.
- Stuffing the context with irrelevant chunks.
- Ignoring retrieval quality while tuning the generation prompt.
- No timeout/retry/fallback - provider hiccup takes down the feature.
- Logging full prompts/responses with PII.
- Unbounded conversation history.
- Semantic cache returning a wrong answer.
- LLM-as-judge treated as ground truth.
- Latency measured only around the model call.

## Security Considerations

Treat model output as untrusted input (it can contain injected instructions or malicious markup) and treat retrieved content as untrusted too. Enforce authorization outside the model. Never put secrets in prompts or tool schemas. Redact PII before sending to a provider unless the contract allows it, and understand the provider's retention/training terms. Validate any URL or command the model proposes before acting. Prompt injection is an architectural problem - see `prompt-injection-defense`.

## Deliverables

- Task contract with measurable quality criteria.
- Versioned prompts and model choice with rationale.
- Structured output + validation + fallback.
- Retrieval design with ACL filtering and citations.
- Eval set with metrics and CI thresholds.
- Cost/latency budget and instrumentation.
- Privacy/retention policy for prompts and outputs.

## Completion Criteria

- [ ] LLM justified over deterministic alternatives.
- [ ] Task contract and eval set exist.
- [ ] Outputs schema-validated with bounded repair and fallback.
- [ ] Retrieval authorized, evaluated, and cited.
- [ ] Timeouts, retries, fallback, circuit breaker.
- [ ] Cost and latency measured within budget.
- [ ] Guardrails on input and output; high-stakes actions reviewed.
- [ ] No PII/secrets in logs; retention defined.
- [ ] Regression evals run on every prompt/model/retriever change.
