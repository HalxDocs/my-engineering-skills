---
name: debugging-mastery
description: Find root causes with evidence - reproduce, minimize, instrument, bisect, hypothesize, fix, and prove the fix.
license: MIT
metadata:
  halx:
    category: engineering-foundations
    version: 0.1.0
    maturity: reviewed
    tags: [debugging, root-cause, reproduction, bisect, profiling, incident]
    last_reviewed: "2026-12-16"
    references:
      - https://git-scm.com/docs/git-bisect
      - https://go.dev/blog/pprof
      - https://developer.mozilla.org/en-US/docs/Learn_web_development/Debugging
---

# Debugging Mastery

## Mission and Scope

Move from a reported symptom to a proven root cause and a verified fix, using reproducible evidence instead of speculative edits. Applies to code defects, test failures, performance regressions, environment problems, and intermittent production issues.

Incident command during a live outage is a separate concern; use the incident-response playbook first, then return here for the root cause.

## When to Use

Use when:

- Something fails and the cause is not obvious from the error message.
- A bug is intermittent, environment-specific, or "works on my machine".
- A test is flaky or a build broke without an obvious change.
- Performance degraded and you need to find where.
- You have already made one speculative fix and it did not work (stop and use this process).

When not to use:

- The error message names the exact cause and the fix is trivial - fix it and add a test.
- A live incident needs mitigation first - mitigate, then debug.
- The "bug" is a misunderstanding of intended behaviour - clarify requirements instead.

## Required Inputs

- Exact symptom: error text, stack trace, failing command, expected vs. actual.
- Reproduction attempt: steps, inputs, environment (OS, versions, commit SHA, config).
- Access: code, logs, metrics, database read access, ability to run locally.
- Constraints: production access, data sensitivity, time.

If you cannot reproduce, say so and switch to evidence collection (logs, traces, metrics) before changing code.

## Workflow: The Debugging Loop

### 0. Stabilize the situation

If users are affected: mitigate first (feature flag off, rollback, scale, failover), preserve evidence (logs, heap/goroutine dumps, metrics snapshots), then debug. Record the timeline.

### 1. Reproduce

Make the failure deterministic and fast:

- Exact command, input, environment, commit.
- Reduce time to failure (smaller dataset, tighter loop, unit-level harness).
- If intermittent: quantify it (N failures per 1000 runs) and capture context of failures vs. successes (timestamp, input, concurrency, host).

A reproduction you can run 10 times per minute is worth more than any guess.

### 2. Read the evidence before touching code

- Full error and stack trace (read bottom-up for Go/Python, top-down for JS async chains).
- Logs around the failure, with correlation ids.
- `git log`/`git diff` since the last known-good state.
- Recent config, dependency, or environment changes (including "nothing changed" - prove it).

### 3. Minimize

Delete inputs, code paths, config, and dependencies while the failure persists. Techniques:

- Comment out / bypass unrelated components.
- Delta debugging on input data.
- `git bisect` across commits (automate with `git bisect run ./test.sh`).
- Disable recently added features/flags one at a time.

Stop when the failure depends on the smallest set of factors you can explain.

### 4. Form a hypothesis

State it as a falsifiable claim:

```text
H1: The request handler reuses a buffer across goroutines, so concurrent
    responses contain mixed data. Prediction: failures only under concurrency,
    and the corrupted bytes belong to another request's payload.
```

Rules: one hypothesis at a time, with a prediction that distinguishes it from alternatives. Rank by likelihood and cost to test.

### 5. Test the hypothesis with the cheapest discriminating experiment

- Add targeted logging/instrumentation at the boundary (not printf spam everywhere).
- Write a test that fails iff the hypothesis is true.
- Inspect runtime state: debugger, `pprof`, heap dump, `SIGQUIT` goroutine dump, `EXPLAIN ANALYZE`, network capture, `strace` (read-only).
- Change one variable at a time.

Outcomes: confirmed -> step 6; refuted -> record and return to 4 with new information. Never "fix" multiple things at once.

### 6. Identify the root cause, not just the symptom

Ask "why" until you reach a cause you can fix with a rule, not a patch:

```text
Symptom: nil pointer on order.Total
Why: order loaded without items
Why: repository query omitted a preload
Why: preload list is maintained manually per query
Root cause: data access exposes partial aggregates with no invariant check.
Fix: query returns fully-initialized aggregate or an explicit error; add invariant test.
```

The last "why" is where the durable fix lives. A fix that only silences the symptom will regress.

### 7. Fix and prove it

- Write a failing regression test first.
- Fix the smallest thing that addresses the root cause.
- Run the test: it must pass for the right reason (not by skipping/loosening).
- Run the broader suite, race detector, linters.
- Re-run the original reproduction.
- Check adjacent paths that shared the root cause (same bug class elsewhere).

### 8. Prevent recurrence

- Regression test committed.
- Error message or invariant improved so the next occurrence is easier to diagnose.
- Observability added if detection was slow.
- Note systemic causes (missing validation, unclear ownership) in the report.

## Decision Guide

| Symptom | First move |
| --- | --- |
| Deterministic test failure | Read stack, reproduce, minimize input |
| Intermittent / flaky | Quantify, capture failing vs passing context, check time/randomness/order/concurrency |
| Works locally, fails CI | Compare versions, env vars, timezone, filesystem case, resource limits, cached state |
| Performance regression | Measure with a profiler before changing code (see `go-profiling`) |
| Memory growth | Heap profile over time, goroutine/handle counts, retention analysis |
| Data corruption | Stop writes if possible, snapshot, trace the write path, check concurrency |
| Third-party dependency suspicious | Pin/bisect versions, read changelog, reproduce in isolation |
| Production-only | Preserve evidence, compare config/traffic/data, use canary or replay |

## Verification

The bug is fixed when:

- The original reproduction no longer fails, repeatedly.
- A regression test fails on the old code and passes on the new (demonstrate both).
- No test was weakened or skipped to make it pass.
- Adjacent paths with the same cause are checked.
- The explanation accounts for all observed symptoms, including the weird ones. Unexplained observations are open questions, not noise.

## Common Mistakes

- **Shotgun debugging**: changing several things and keeping whatever "works" - you learn nothing and keep the other bugs.
- **Fixing the symptom** (nil check) without the cause (partial object).
- **Not reproducing** and "verifying" by reasoning alone.
- **Trusting the error message's location** - it is often one frame away from the cause.
- **Ignoring the second bug**: intermittent failures often have more than one cause.
- **Deleting evidence** (restarting the process, clearing logs) before capturing it.
- **Skipping the regression test** because "it was obvious".
- **Blame-driven debugging**: "it worked before X's commit" must be proven with bisect, not asserted.
- **Debug prints left in the code** or logging secrets/PII.

## Security Considerations

- Treat logs, dumps, and error payloads as sensitive: they may contain tokens, PII, or customer data. Redact before sharing; never commit them.
- Read-only first in production: no ad-hoc code changes on live systems; use flags/rollback through normal process.
- Be careful with debuggers/`ptrace`/attaching to production processes - they pause execution and may require elevated privileges.
- Do not reproduce with real customer data; use sanitized or synthetic data.
- Third-party packages installed for debugging can run arbitrary code - review before installing.
- If the bug is a security defect, follow the private disclosure process, not a public issue.

## Deliverables

- Reproduction (command/input) or evidence trail if reproduction is impossible.
- Root-cause statement with the chain of evidence.
- Minimal fix + regression test.
- Verification output (before/after).
- Short post-mortem for non-trivial bugs: timeline, cause, detection, prevention.

## Completion Criteria

- [ ] Failure reproduced or evidence-based cause established.
- [ ] Problem minimized to the relevant factors.
- [ ] Hypothesis confirmed by a discriminating experiment.
- [ ] Root cause explained, not just the symptom.
- [ ] Regression test fails before and passes after.
- [ ] Full suite / race detector / linters pass.
- [ ] Original reproduction verified fixed.
- [ ] Adjacent occurrences checked.
- [ ] Evidence preserved and redacted.
- [ ] Prevention actions recorded.

## References

- git-bisect: <https://git-scm.com/docs/git-bisect>
- Go pprof: <https://go.dev/blog/pprof>
- MDN, Debugging: <https://developer.mozilla.org/en-US/docs/Learn_web_development/Debugging>
