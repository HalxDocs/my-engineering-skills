---
name: code-review
description: Review a change for correctness, security, operability, tests, and maintainability - with actionable, prioritized comments.
license: MIT
metadata:
  halx:
    category: engineering-foundations
    version: 0.1.0
    maturity: reviewed
    tags: [code-review, pull-requests, correctness, security, review-culture]
    last_reviewed: "2026-12-16"
    references:
      - https://google.github.io/eng-practices/review/
      - https://conventionalcomments.org/
---

# Code Review

## Mission and Scope

Find defects and risks in a change before they reach users, and leave feedback that is actionable, prioritized, and respectful. Review is a risk-reduction activity, not a style tribunal.

Covers reviewing code written by humans or AI agents, of any size, in any language.

## When to Use

Use when:

- Reviewing a pull request, patch, or diff.
- Reviewing your own change before submitting.
- Reviewing generated or AI-authored code (raise scrutiny, not lower it).
- Reviewing a design-adjacent change where the diff reveals architecture.

When not to use:

- The change is a pure formatting/typo fix - skim and approve.
- You lack context and cannot obtain it - ask first rather than guessing.
- You are the author: use the self-review checklist here, but a second reviewer is still required for risky changes.

## Required Inputs

- The diff **and** the surrounding code (never review a diff in isolation if behaviour depends on context).
- The linked issue/design and acceptance criteria.
- Test results and CI status.
- Ability to run the code or tests locally (strongly preferred for risky changes).
- Project conventions (style guide, architecture docs).

## Procedure

### 1. Triage the change (2 minutes)

Answer before reading line by line:

- What does this change do, and why?
- What is the blast radius: auth, money, data migration, public API, concurrency, dependencies, config, infra?
- Is it reviewable in size? If it is huge, ask for a split or review commit by commit.
- What evidence is provided: tests, benchmarks, manual verification, rollout plan?

Risk tier drives depth:

| Tier | Examples | Depth |
| --- | --- | --- |
| Low | docs, comments, isolated refactor with tests | Skim, check correctness of claims |
| Medium | feature logic, API addition, performance-sensitive path | Full pass + run tests |
| High | auth, payments, migrations, crypto, concurrency, CI permissions, dependencies | Full pass + adversarial + run + second reviewer |

### 2. Read for intent first

Read the PR description and tests before the implementation. Tests state intended behaviour; the description states intent. Then read the diff top to bottom once without commenting.

### 3. Review in passes (not one chaotic read)

Pass A - **Correctness**: logic errors, off-by-one, wrong conditions, nil/null handling, error paths, resource leaks, concurrency, boundary values, state transitions, idempotency.

Pass B - **Security**: input validation, authorization on every operation (not just the route), injection (SQL/shell/path/template), deserialization, secrets, crypto, SSRF, tenant isolation, logging of sensitive data, dependency risk.

Pass C - **Data and compatibility**: schema changes, migrations and rollback, backward compatibility, serialization changes, default values, data loss, retention/deletion.

Pass D - **Operability**: failure modes, timeouts, retries, observability, config defaults, feature flags, rollout/rollback, resource usage.

Pass E - **Tests**: do they test behaviour or implementation? Are failure and edge cases covered? Would they fail if the code were wrong (mutation check by reasoning)? Are they deterministic?

Pass F - **Maintainability**: naming, duplication, dead code, complexity, boundary violation, docs. Lowest priority - do not let it crowd out A-D.

### 4. Run it when risk warrants

```bash
# review a pull request locally by number
N=123
git fetch origin "pull/$N/head:pr-$N" && git checkout "pr-$N"
# then run the project's build and test commands, and try an edge case the tests miss
```

Evidence beats reading for anything in the High tier.

### 5. Write the review

Comment taxonomy (prefix each comment):

- `blocking:` must change before merge (bug, security, data loss).
- `question:` you may be missing context - ask, don't assume.
- `suggestion:` improvement, author decides.
- `nit:` cosmetic, never blocks.
- `praise:` genuinely good work (use sparingly and specifically).
- `fyi:` context for later, no action.

Rules:

- Explain **why** and, when possible, show the fix.
- One concern per comment; link to lines and standards.
- Summarize: overall verdict, the blocking items, and what you did not review.
- Do not restate the diff; comment where you add information.
- If you cannot finish the review, say which parts you covered.

```markdown
## Review summary
Verdict: request changes
Blocking:
1. `path/file.go:42` - unchecked error can drop payments on retry.
Questions:
- Is the 30s timeout intentional for the batch job?
Not reviewed: migration `0007_...` (needs DBA review).
```

### 6. Follow up

- Re-review only the changed parts plus their interaction.
- Resolve or re-raise each blocking item explicitly.
- Approve when blocking items are addressed - do not hold approval hostage to nits.

## Decision Guide

| Question | Rule |
| --- | --- |
| Block or suggest? | Block only for correctness, security, data loss, broken tests, or violated project standards. |
| Style disagreement? | Defer to the formatter/linter or the surrounding code; it is a nit at most. |
| Large PR? | Ask for a split; if impossible, review commit by commit with a summary. |
| Generated code? | Review the generator and inputs, skim output. |
| AI-generated code? | Same bar plus: check for plausible-but-wrong logic, invented APIs, missing edge cases, over-broad changes. |
| Unfamiliar area? | Ask for a domain reviewer; state your limits. |
| Author disagrees? | Discuss with evidence; escalate to a maintainer if unresolved. |

## Verification

A review is complete when:

- Every changed file was read in context (or explicitly marked not reviewed).
- High-risk areas received an adversarial pass and, where practical, execution.
- Each finding has a severity and an actionable explanation.
- Tests were assessed for meaningfulness, not just presence.
- The verdict is explicit.

## Common Mistakes

- **Rubber-stamping** large or AI-generated diffs.
- **Style-only reviews**: 30 nits, zero correctness checks.
- **Bike-shedding** while missing a data-loss bug.
- **Reviewing the diff without the surrounding code** or the tests.
- **Vague comments** ("this is bad", "can we improve this?") with no reason or direction.
- **Blocking on preference**, or approving with unresolved blocking issues.
- **Not running anything** for high-risk changes.
- **Trusting the PR description** over the code.
- **Ignoring the migration/rollback** in a schema change.
- **Commenting on a stale diff** - re-read after force-push-like updates (branches may be rebased).

## Security Considerations

- Verify authorization is enforced server-side on each operation, not only at the route/UI.
- Look for injection in every sink: SQL, shell, file paths, templates, headers, deserialization, regex (ReDoS).
- Check secrets: none in code, tests, fixtures, logs, CI files; ensure tokens come from secret stores.
- Check CI changes for permission escalation, unpinned actions, and untrusted code with secrets.
- Dependencies: new packages deserve justification, license and maintenance checks, and lockfile review.
- Do not paste production secrets or customer data into review comments.

## Deliverables

- Review with explicit verdict and prioritized comments.
- Notes on what was not reviewed.
- Follow-up items for deferred concerns.

## Completion Criteria

- [ ] Intent and acceptance criteria understood.
- [ ] Risk tier assigned and depth matched.
- [ ] All files read in context or marked unreviewed.
- [ ] Correctness, security, data, operability, tests, and maintainability passes done.
- [ ] High-risk changes executed or a reviewer with that capability requested.
- [ ] Comments are specific, prioritized, and explain why.
- [ ] Verdict stated; blocking items unambiguous.
- [ ] Follow-up items recorded.

## References

- Google Engineering Practices, Code Review: <https://google.github.io/eng-practices/review/>
- Conventional Comments: <https://conventionalcomments.org/>
