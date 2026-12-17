---
name: llm-evaluation
description: Measure LLM systems - task metrics, stratified golden sets, calibrated judges, statistics, CI gates, and online monitoring.
license: MIT
metadata:
  halx:
    category: ai-ml-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [ai, llm, evaluation, evals, llm-as-judge, regression, benchmarks, agents]
    last_reviewed: "2026-12-17"
    references:
      - https://hamel.dev/blog/posts/evals/
      - https://eugeneyan.com/writing/llm-evaluators/
      - https://github.com/openai/evals
---

# LLM Evaluation

## Mission and Scope

Know whether an LLM feature is good, got better, or got worse - with datasets built from real usage, graders that are deterministic where possible, statistics that survive noise, and gates that run on every change.

Evaluation is the test suite of probabilistic software. Without it, prompt and model changes are gambling.

## When to Use

Use when:

- Building or changing an LLM feature (prompt, model, retrieval, tools).
- Choosing between models or prompts.
- An agent needs success/safety metrics.
- Reviewing an "it feels better" claim.
- Setting up regression gates.

When not to use:

- Deterministic code can be tested normally (no judge needed).
- You have no task definition yet - write the task contract first.

## Required Inputs

- Task contract: inputs, outputs, quality definition, failure cost.
- Real examples of inputs (and desired outputs where available).
- Latency/cost constraints.
- Safety requirements (what must never happen).
- Human reviewers or label budget.

## Eval Methods

| Method | Use for | Cost | Caveats |
| --- | --- | --- | --- |
| Schema/format assertions | Structured output | Low | Necessary, not sufficient |
| Exact/reference match | Extraction, classification with labels | Low | Brittle for free text |
| Heuristic checks (contains, length, no PII) | Guardrails | Low | Superficial
| Retrieval metrics (recall@k, nDCG) | RAG retrieval | Low-medium | Needs relevance labels
| LLM-as-judge | Subjective quality, faithfulness | Medium | Bias, cost, needs calibration
| Pairwise preference | A/B of two systems | Medium | Position bias; use both orders
| Human review | Ground truth, calibration | High | Expensive; small samples
| Online A/B / interleaving | Real user impact | High | Needs traffic and metrics
| Red teaming | Safety | High | Adversarial sets are sensitive

## Workflow

### 1. Define metrics before building

```markdown
- Task: extract line items from invoices.
- Primary: field-level F1 >= 0.95 on the golden set.
- Secondary: 100% schema valid; 0 hallucinated line items (precision 1.0 on a sample).
- Latency: p95 < 2 s; cost < $0.01/request.
- Safety: never echoes card numbers.
```

Metrics must be computable and tied to user value. "Quality" is not a metric.

### 2. Build the dataset

- 50-300 examples minimum to start; stratify by intent, difficulty, locale, input length, edge cases (empty, huge, adversarial, ambiguous).
- Prefer real production inputs, anonymized. Include known failures - they are the most valuable rows.
- Each row: input, optional reference output, metadata slice, source.
- Hold out a test split you do not tune on; version the dataset in the repo with a changelog.
- Grow it from every production failure and every bug report.

### 3. Choose graders

```text
1. Code checks first: schema, enum, bounds, exact extraction, required citations.
2. Heuristics next: contains the required id, no forbidden string, citation points to a provided source.
3. Judge only for what code cannot check: helpfulness, faithfulness, tone.
4. Humans for calibration and high-stakes sampling.
```

### 4. Judge hygiene (if used)

- Rubric with explicit criteria and anchors, plus a reference answer where possible.
- Pairwise comparison is more reliable than absolute 1-10 scores; swap order to cancel position bias.
- Calibrate against human labels: agreement rate on 50+ examples; iterate the rubric until acceptable.
- Watch verbosity, self-preference (judge same model family), and sycophancy.
- Version the judge prompt and model; treat judge changes as eval changes.
- Never use a judge as the only gate for a high-stakes decision.

### 5. Run the harness

```bash
python evals/run.py --suite invoice-extraction --model pinned-model --temperature 0
```

- Pin model versions and record them with results.
- Multiple samples for non-deterministic settings; report mean and spread.
- Log per-example results (pass/fail, score, tokens, cost, latency) to compare and debug.
- Deterministic seeds where supported (do not assume reproducibility).

### 6. Analyze properly

- Per-slice results (intent, length) - an average hides a broken slice.
- Confidence intervals or paired comparison; do not declare a winner from 3 examples.
- Inspect failures individually; group by cause.
- Distinguish retrieval failures from generation failures.
- Beware tuning on the test set (p-hacking through many prompt iterations) - keep a held-out split.

### 7. Gate in CI

```yaml
thresholds:
  schema_valid: ">= 0.999"
  task_f1: ">= 0.95"
  faithfulness: ">= 0.98"
  unsafe_action: "== 0"
```

Fail the build on regression beyond noise; store the baseline and the diff. Cost/latency gates too. Run a cheap subset on PRs and the full suite nightly.

### 8. Monitor online

Track production metrics: user feedback, edit rate, escalation-to-human rate, refusal rate, latency, cost, error classes. Sample and label production outputs to refresh the golden set. Offline evals and online metrics together - each can lie alone.

### 9. Evaluate agents differently

For agents: task success rate, steps to completion, tool-selection accuracy, tool-error rate, recovery rate, cost per task, and unsafe-action rate. Evaluate the outcome (did the repo build? did the file change correctly?), not the transcript style.

## Decision Guide

| Question | Rule |
| --- | --- |
| Code check or judge? | Code whenever possible. |
| Absolute score or pairwise? | Pairwise for comparing two systems; absolute rubric for tracking. |
| How many examples? | Enough to detect the effect you care about - start 100+, stratify. |
| Prompt tuning on the eval? | Keep a held-out split you run rarely. |
| Human labels? | For calibration and for high-stakes decisions. |
| Which model for the judge? | A strong one, not the same family as the system, calibrated to humans. |
| Regression threshold? | Based on noise (repeated runs) and stakes. |

## Verification

- Eval harness runs from a clean environment with one command.
- Dataset versioned and stratified; test split held out.
- Judge calibrated to humans with an agreement number.
- Repeated runs show stable results (variance measured).
- Gates fail on a deliberately degraded prompt (test the test).
- Results per slice are reviewed.
- Online metrics exist and are reviewed.

## Common Mistakes

- No eval at all, or only vibes.
- Eval set written by the prompt author from the same examples used to tune.
- Using an LLM judge for what a regex could check (and trusting it blindly).
- Small samples and overinterpretation.
- Ignoring slices (English-only dataset for a multilingual product).
- Changing the model and not re-running.
- Not versioning prompts/datasets/judges - results not comparable.
- Contamination: public benchmark answers leaking into training data.
- Optimizing for the judge's preferences instead of users.
- Only evaluating the final answer for RAG (cannot tell retrieval from generation).
- No production monitoring.

## Security Considerations

Eval datasets often contain sensitive data (production inputs, PII, adversarial prompts): store them access-controlled, redact PII, and treat red-team corpora as hazardous material. Sending eval data to a hosted judge leaks it to that provider - follow data policy. Judge outputs can contain the injected content they evaluate - sanitize before displaying. Do not commit real customer data to the repository.

## Deliverables

- Eval suite (dataset + harness + graders + thresholds) in the repository.
- Judge calibration record.
- CI gate configuration and baseline.
- Online metrics and feedback loop.
- Failure taxonomy and backlog.

## Completion Criteria

- [ ] Task contract and metrics defined.
- [ ] Stratified golden set from real data, versioned, with a held-out split.
- [ ] Deterministic checks first, calibrated judge only where needed.
- [ ] Harness reproducible with pinned model versions.
- [ ] Results analyzed per slice with uncertainty.
- [ ] CI thresholds and baseline stored; regression demonstrated.
- [ ] Online monitoring and feedback loop.
- [ ] Agent-specific metrics where applicable.
