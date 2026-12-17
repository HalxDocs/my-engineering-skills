---
name: refactoring
description: Change code structure safely - characterization tests, small steps, seams, strangler migration, and measured outcomes.
license: MIT
metadata:
  halx:
    category: engineering-foundations
    version: 0.1.0
    maturity: reviewed
    tags: [refactoring, legacy-code, technical-debt, strangler-fig, testing]
    last_reviewed: "2026-12-16"
    references:
      - https://refactoring.com/
      - https://martinfowler.com/bliki/StranglerFigApplication.html
      - https://understandlegacycode.com/blog/a-process-to-do-safe-changes-in-a-complex-codebase/
---

# Refactoring

## Mission and Scope

Improve the internal structure of code without changing its observable behaviour, in small, verifiable steps that can be reviewed, reverted, and paused safely. Includes approaching legacy code that has no tests.

Refactoring is not rewriting. A rewrite is a product decision with a migration plan (see the strangler workflow below), not a "cleanup".

## When to Use

Use when:

- Preparing a feature: make the change easy, then make the easy change.
- A defect's root cause is structural (duplication, unclear ownership, hidden coupling).
- Tests are hard to write because code is entangled.
- Performance work needs a clearer baseline.
- A file/function has become the bottleneck of every change.

When not to use:

- The code works and nobody needs to change it - debt that is not on a path to change can wait.
- You are mid-incident - fix forward, refactor after.
- The task is a behaviour change - separate the refactor commit from the behaviour commit.
- The design is unknown - investigate first (see `clean-architecture`).

## Required Inputs

- The code and its test/build commands.
- A definition of "behaviour must not change": tests, golden files, API contracts, metrics.
- Ownership and review expectations.
- Timebox and a stopping condition.

## Workflow

### 1. Establish the safety net

If tests exist: run them, record the baseline (pass/fail counts - do not "fix" pre-existing failures silently).

If tests do not exist: write **characterization tests** around the behaviour you are about to touch.

Rules for characterization tests:

- Assert current behaviour, even if it looks wrong (you are pinning, not judging).
- Start at the highest useful level (integration/HTTP/CLI) where behaviour is observable.
- Use golden files for complex output.
- Cover the paths you will refactor, not the whole system.
- Note suspicious behaviour for a separate fix.

```bash
go test ./... -count=1
npm test -- --runInBand
pytest -q
```

### 2. Define the target and the smallest first step

Write one sentence: "Extract pricing rules from the HTTP handler into a pure package so they can be tested without a server."

Then find the first mechanically safe step:

- Rename a symbol (IDE-wide, compiler-checked).
- Extract a function.
- Introduce a seam (parameter/interface) without moving logic.
- Move a file.
- Deduplicate two identical blocks.

Each step must leave the build and tests green.

### 3. Choose a strategy by risk

| Situation | Strategy |
| --- | --- |
| Well-tested module | Direct refactors in small commits |
| Weakly tested but understandable | Characterization tests -> extract -> test the extracted unit |
| Tangled legacy, high risk | Mikado method or strangler fig |
| Multiple teams depend on it | Strangler with old path preserved behind a flag |
| Performance-sensitive | Benchmark first, refactor, benchmark after |
| Database schema involved | Expand/contract migration, never big-bang |

**Mikado method** (for risky, exploratory refactors): try the goal change; when it breaks, record the blocker as a prerequisite; revert; repeat on prerequisites; once prerequisites are green, redo the goal. The prerequisite graph is your plan.

**Strangler fig**: put the new implementation behind the same interface, route a fraction of callers (or one endpoint) to it, compare behaviour, shift traffic, delete the old path when unused.

### 4. Work in atomic commits

- One refactoring per commit; message states the transformation (`refactor: extract OrderPricing from HTTP handler`).
- No behaviour changes mixed in. If you must fix a bug discovered on the way, commit it separately with a test.
- Keep the branch short-lived; rebase carefully, never rewrite shared history.

### 5. Verify continuously

After every step: build, tests, type checker, linter. For risky paths also: golden files, contract tests, benchmark comparison, canary in staging.

Use a mutation-style check by reasoning: if I break this test assertion, would it fail? If not, the test is decorative.

### 6. Measure and stop

Refactoring is done when the stated goal is met - not when the file looks prettier. Useful measures:

- Tests that no longer need I/O.
- Files touched per typical change.
- Complexity (cyclomatic/cognitive) of the target function.
- Duplication percentage in the module.
- Build/test time.
- Benchmark delta (must be within noise, or improved).

Stop if the work expands beyond the timebox; leave the tree green and write down what remains.

### 7. Remove the scaffolding

Delete old code paths, feature flags, and characterization tests that are superseded by real regression tests. Leaving both paths is the most common way refactors rot.

## Decision Guide

| Question | Rule |
| --- | --- |
| Refactor now or later? | Now if it blocks the current change; later if it is cosmetic and off the path. |
| Extract or rewrite? | Extract while behaviour is pinned; rewrite only with a migration plan and parity testing. |
| Test level for safety net? | Highest level that is fast enough and observes the behaviour you change. |
| Big PR or many small? | Many small; reviewers can follow transformations. |
| Database change? | Expand (add) -> migrate/backfill -> switch reads -> contract (remove) with rollback at each stage. |
| Refactor + feature together? | Only if truly inseparable; then say so explicitly in the PR and review much harder. |

## Verification

- Baseline test results match after every step (same failures, no new ones).
- Behavioural parity: golden files, contract tests, or output diffs unchanged (except intentional, separately committed changes).
- Public API unchanged (or a documented, versioned change).
- Benchmarks within noise or better.
- No dead code left: old path removed.
- Diff is reviewable: mostly mechanical transformations.

## Common Mistakes

- **Refactoring without a safety net** on code whose behaviour you do not fully understand.
- **Mixing behaviour change with structure change** in one commit.
- **Big-bang rewrite** behind a "refactor" label.
- **Extracting one level too deep** - endless wrappers with no semantic gain.
- **Keeping both old and new paths forever.**
- **Chasing a metric** (duplication percentage) instead of a change-cost problem.
- **Breaking public APIs** silently.
- **Rewriting tests to match new implementation** rather than preserving behaviour assertions.
- **Not committing frequently enough** to bisect a regression.

## Security Considerations

- A refactor must not weaken auth checks, validation, or error handling. Diff security-relevant code paths deliberately.
- Characterization tests can enshrine insecure behaviour - record it and raise a separate security fix; do not silently preserve a vulnerability as "expected".
- Database migrations require backups, rollback, and least-privilege credentials; test on a snapshot.
- Do not paste production data into tests; synthesize or anonymize.
- Refactoring dependencies (upgrades) is a security-relevant change: read the changelog and audit advisories.

## Deliverables

- Series of small refactoring commits with green tests at each step.
- Characterization tests (kept or replaced by proper regression tests).
- Before/after metrics.
- Removal of the old path.
- Notes on remaining debt and follow-ups.

## Completion Criteria

- [ ] Baseline recorded and safety net in place.
- [ ] Target stated and achieved.
- [ ] Each step green (build, tests, lint, types).
- [ ] Behaviour proven unchanged (or change committed separately).
- [ ] Old code path and scaffolding removed.
- [ ] Metrics measured before/after.
- [ ] PR describes the transformations and the evidence.

## References

- Martin Fowler, Refactoring: <https://refactoring.com/>
- Martin Fowler, Strangler Fig: <https://martinfowler.com/bliki/StranglerFigApplication.html>
- Understand Legacy Code, safe change process: <https://understandlegacycode.com/blog/a-process-to-do-safe-changes-in-a-complex-codebase/>
