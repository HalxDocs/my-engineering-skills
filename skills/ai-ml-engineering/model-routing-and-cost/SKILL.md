---
name: model-routing-and-cost
description: Choose models per request and control LLM cost - capability tiers, cascades, caching, token budgets, and eval-backed routing.
license: MIT
metadata:
  halx:
    category: ai-ml-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [ai, llm, model-routing, cost, latency, caching, token-budget, fallback]
    last_reviewed: "2026-12-17"
    references:
      - https://www.anthropic.com/news/prompt-caching
      - https://platform.openai.com/docs/guides/prompt-caching
      - https://artificialanalysis.ai/
---

# Model Routing and Cost

## Mission and Scope

Send each request to a model that can meet its quality bar at acceptable latency and cost - with evidence that routing does not silently degrade quality on the slices that matter.

Routing is a product decision backed by evals, not a way to save money by hoping.

## When to Use

Use when:

- Multiple models or providers are available.
- Cost or latency is unacceptable and quality is already measured.
- Building a cascade (cheap first, escalate on failure).
- Setting budgets per tenant, request, or feature.
- A model upgrade or price change forces a re-decision.

When not to use:

- You have no eval set - routing without measurement is gambling (`llm-evaluation` first).
- One model is the only provider, or cost is not a problem yet.

## Required Inputs

- Per-task quality metrics per candidate model (from your eval set, not marketing benchmarks).
- Latency distribution per model per region.
- Price per input/output/cached token and rate limits.
- Traffic mix (task types, sizes) and growth.
- Budgets and tenancy constraints.
- Data-residency/allowed-provider constraints.

## Workflow

### 1. Measure the baseline

```text
For each task slice (intent, input length, difficulty):
  model A: quality 0.94, p95 1.2 s, $0.004/req
  model B: quality 0.91, p95 0.4 s, $0.0008/req
  model C: quality 0.97, p95 2.5 s, $0.02/req
```

If you do not have these numbers, stop and build the eval.

### 2. Define the quality floor per slice

Some slices tolerate a cheaper model; others (money, legal, security) do not. Write it down:

```markdown
- Classification of support tickets: floor 0.90, cheap model acceptable if >= floor.
- Extraction of invoice totals: floor 0.99 - use the strong model, validate, escalate on mismatch.
```

### 3. Choose the routing shape

| Strategy | How | Use when |
| --- | --- | --- |
| Static per task | Hard-code model per feature | Quality differences are clear per slice |
| Cascade | Cheap first, verify, escalate | Verification is cheap (schema, confidence, judge, exact match) |
| Difficulty classifier | Route by input features/length | You have labelled difficulty data |
| Fallback only | Strong model, cheaper on error/timeout | Reliability, not cost |
| Ensemble | Multiple models, choose best | Offline/high-stakes only - expensive |

Start with static routing plus a fallback. Cascades are powerful but need a reliable verifier - a bad verifier means silent quality loss.

### 4. Implement with observability

```text
log: request id, task, chosen model, reason (route), tokens in/out/cached,
     latency, cost, quality signal (schema valid, verifier result, user feedback)
```

The router must be debuggable: why did this request go there? A router you cannot explain is a bug source.

### 5. Control tokens, not just model choice

Usually the bigger lever:

- Trim context to what the task needs (retrieval precision beats dumping 20 chunks).
- Cache stable prefixes (system prompt, long documents) with provider prompt caching.
- Cap `max_tokens` output; ask for concise structured output.
- Batch non-interactive work.
- Deduplicate identical requests (exact-match cache) with TTL and tenant-safe keys.
- Summarize long history instead of resending it.

Semantic caching is risky: a wrong cached answer is worse than a slow one. Only with high similarity thresholds, tenant isolation, and invalidation.

### 6. Budgets and guardrails

- Per-request token/time budget; per-tenant/time-window budget.
- On exhaustion: degrade (cheaper model with quality floor, shorter context), queue, or fail clearly - never silently truncate the user's request.
- Alerts on cost anomalies and on a routing shift (e.g. 30% of traffic suddenly escalating).
- Rate limits per tenant; protect shared provider quotas.

### 7. Verify quality after routing

Run the eval suite through the router (not just the model). Slice by route. A routing change must show: cost down, latency same or better, quality unchanged per slice. Escalation rate and repair rate are quality canaries.

### 8. Re-evaluate on change

Model versions, prices, and providers change monthly. Keep the eval runnable and re-run on: new model, price change, quality complaint, quarterly.

## Decision Guide

| Question | Rule |
| --- | --- |
| Cheap model for everything? | Only where its eval meets the slice floor. |
| Cascade or classifier? | Cascade when a cheap verifier exists; classifier when difficulty is predictable from input. |
| Fallback on error? | Yes, to a model known to work - and record it. |
| Cache responses? | Exact-match with tenant-scoped keys and TTL; semantic only with strict controls. |
| Prompt cache? | For long stable prefixes; keep the prefix identical or the cache misses. |
| Trim context or upgrade model? | Trim first - irrelevant context hurts quality and cost. |
| Budget exhausted? | Degrade with a stated quality floor or fail; never silently produce worse output labelled as normal. |

## Verification

- Per-slice quality measured for each route and at or above floor.
- Cost per request and total budget tracked and within target.
- Latency p95 per route within SLO.
- Fallback path tested (provider error/timeout).
- Cache keys tenant-safe and TTL applied (test cross-tenant).
- Budget exhaustion behaviour tested.
- Routing reason logged.
- Token counts (input/output/cached) attributed per feature.

## Common Mistakes

- Routing by price without evals.
- Optimizing cost and losing quality on a low-traffic but high-value slice.
- A cascade with a weak verifier that accepts bad cheap output.
- Unbounded retries across models (cost and latency explosion).
- Caching responses across tenants or without invalidation.
- Ignoring output tokens (often the larger cost).
- Measuring only the model call, not the whole request (retries, tools, context).
- Prompt cache defeated by a changing prefix.
- No cost alerts until the invoice arrives.
- Upgrading models without re-running evals.

## Security Considerations

Cache keys must include tenant/identity or you will serve one customer's data to another. Prompt and response caches hold sensitive content - encrypt, restrict, and expire. Routing to a different provider changes data residency, retention, and subprocessors - a policy decision, not a config detail. Fallback providers must meet the same security bar. Logs with prompts/responses need redaction. Provider quotas are a shared resource - rate-limit and isolate tenants.

## Deliverables

- Baseline quality/latency/cost table per slice.
- Routing policy with quality floors and rationale.
- Router implementation with decision logging.
- Token-reduction measures.
- Budgets, alerts, and degradation policy.
- Post-routing eval evidence.
- Re-evaluation trigger list.

## Completion Criteria

- [ ] Baseline measured per slice.
- [ ] Quality floor per slice defined.
- [ ] Routing shape chosen and justified.
- [ ] Router logs model, reason, tokens, cost, latency.
- [ ] Context/token optimizations applied without quality loss.
- [ ] Caching tenant-safe with TTL.
- [ ] Budgets and exhaustion behaviour implemented.
- [ ] Post-routing evals show no slice regression.
- [ ] Re-evaluation triggers documented.
