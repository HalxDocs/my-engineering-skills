# Skill Authoring Guide

This guide defines what a Halx Engineering Skill is, how to write one that an agent can execute, and how it will be reviewed.

## 1. The Activation Model

An agent sees only a skill's **id, name, and description** until it decides to load the skill. Everything else is invisible at selection time.

Consequences:

- The `description` is the most important sentence you write. Say **what** the skill does and **when** to use it, in the user's vocabulary (symptoms, task names, technologies), not internal jargon.
- The body must make sense on its own once loaded. Do not assume the agent has read another skill first; cross-reference explicitly.
- Keep the id stable. Renaming a skill breaks saved references and installations.

Good:

```yaml
description: Design, review, and debug concurrent Go with bounded resources, context cancellation, and race detection.
```

Weak:

```yaml
description: Go stuff.
```

## 2. Frontmatter Reference

```yaml
---
name: go-concurrency
description: Design, review, and debug concurrent Go with bounded resources, context cancellation, and race detection.
license: MIT
compatibility: OpenCode, Hermes Agent, any Agent Skills-compatible agent
metadata:
  halx:
    category: programming-languages
    subcategory: go
    version: 0.1.0
    maturity: reviewed
    language: go
    tags: [go, concurrency, goroutines, channels, context]
    agents: [opencode, hermes, agent-skills]
    last_reviewed: "2026-12-16"
    references:
      - https://go.dev/doc/effective_go
      - https://pkg.go.dev/context
---
```

Rules:

- `name` must equal the directory name and match `^[a-z0-9]+(-[a-z0-9]+)*$`.
- `description` is required, 20-1024 characters. Aim for 40-160. Hermes Agent's bundled skills use ≤ 60 characters; shorter activates reliably but carries less trigger information. Trade-off deliberately.
- `metadata.halx.category` and `subcategory` must match the path. The validator enforces this.
- `maturity` is one of `draft`, `reviewed`, `stable`, `deprecated`.
- `last_reviewed` is the date a knowledgeable person last verified the content against current sources - not the date you touched the file.
- `references` lists authoritative external sources actually used. Never invent a URL.
- Extra agent-specific keys are allowed but must be optional for portability.

## 3. Required Body Structure

Every skill must contain these sections (heading text is matched case-insensitively):

| Required | Heading should contain | Content |
| --- | --- | --- |
| Activation | `When to Use` | Concrete triggers: tasks, symptoms, file types, technologies. Include `When not to use` in this section. |
| Workflow | `Workflow` or `Procedure` | Numbered, ordered steps an agent executes. Include commands and decision points. |
| Verification | `Verification` | How to prove the work is correct: commands, tests, expected output, review checks. |
| Completion | `Completion Criteria` (or `Quality Gates`, `Definition of Done`) | A checkable list that ends the task. |
| Failure modes | `Common Mistakes`, `Anti-Patterns`, `Failure Modes`, or `Pitfalls` | What goes wrong, how to detect it, what to do instead. |
| Security | `Security Considerations` | Threats specific to this task and the safe defaults. |

Recommended sections (warnings are raised when missing):

- `Mission and Scope` - one paragraph on the job and its boundaries.
- `Required Inputs` - what the agent must have before starting, and what to ask for if missing.
- `Decision Guide` - explicit rules for choosing between options.
- `Deliverables` - artifacts produced.
- `Examples` - good/bad, realistic, labelled.
- `References` - authoritative external sources.

Also useful when applicable: `Language-Specific Notes`, `Performance Considerations`, `Testing`, `Rollout and Rollback`, `Operational Considerations`, `Checklists`.

### Do not mechanically copy every heading

A debugging skill needs a hypothesis loop and evidence rules. A system-design skill needs capacity math and trade-off tables. A security-review playbook needs severity criteria. Adapt the structure to the discipline; the required sections are the floor, not the goal.

## 4. Writing for Agents

Agents execute instructions literally and have no tacit context. Write accordingly:

1. **Imperative, second person.** "Run X. If Y, do Z." Not "developers should generally..."
2. **Specify inputs and outputs.** "Input: the failing test name. Output: root cause with a reproducing command."
3. **Make decisions explicit.** "Choose A when <condition>; choose B when <condition>." Never leave a fork unexplained.
4. **Give exact commands**, with placeholders in angle brackets: `go test -race ./...`.
5. **Define stop conditions.** When to stop investigating, when to escalate, when to ask the user.
6. **Define evidence.** "Reproduce before fixing" beats "understand the problem".
7. **No motivational filler.** Delete "It is important to..." sentences that do not change behaviour.
8. **No fictional certainty.** If something is version-dependent, say so and name the version.
9. **Prefer checklists and tables** for anything the agent must not forget.
10. **Keep the happy path first**, edge cases after, reference material adjacent.

## 5. Progressive Disclosure

`SKILL.md` should stay focused: roughly 100-400 lines for most skills. Move content out when it is:

- Consulted only in specific branches (e.g. per-database failure catalogues).
- Long reference tables, decision trees, or checklists.
- Large good/bad example pairs.
- Runnable fixtures.

```text
go-concurrency/
├── SKILL.md
├── references/
│   ├── failure-modes.md
│   └── patterns.md
└── checklists/
    └── concurrency-review.md
```

Reference every supporting file by relative link from `SKILL.md` (`[failure modes](references/failure-modes.md)`). Unreferenced files will be flagged in review. Do not create the structure mechanically - a 120-line skill with no supporting material is better than a hollow `references/` directory.

Line-count guidance: over 1,200 lines in `SKILL.md` is a warning from the validator and usually a sign to split.

## 6. Technical Accuracy

- Verify claims against current primary sources: language docs, RFCs, OWASP, NIST, CNCF/Kubernetes, vendor docs.
- Distinguish **required** ("must"), **recommended** ("should"), and **context-dependent** ("depends; here is how to decide").
- Never present an insecure configuration as a production default. Label intentionally vulnerable examples as unsafe and show remediation.
- Prefer original explanation over copied documentation. Quote briefly with attribution when exact wording matters.
- State version assumptions: "As of Go 1.22...", "PostgreSQL 16...".
- If you could not verify something, say so in the skill or leave it out. Do not guess.
- Never fabricate benchmarks, adoption numbers, citations, or endorsements.

## 7. Code Examples

- Fenced with a language tag (```` ```go ````).
- Realistic: real package names, error handling, no `foo`/`bar` unless illustrating a pure concept.
- Complete programs where the skill claims "this compiles"; fragments otherwise, clearly marked.
- JSON and YAML examples must parse (validated). Shell examples must be syntactically valid (validated with `bash -n`).
- No secrets, no real credentials, no destructive commands without a prominent warning.
- Show the safe and unsafe version when teaching a vulnerability, with the unsafe one labelled.

## 8. Review Checklist

Before opening a pull request:

- [ ] The description tells an agent when to load it.
- [ ] `When to use` and `when not to use` are both concrete.
- [ ] The workflow is ordered, includes commands, and has decision points.
- [ ] Inputs and outputs are stated.
- [ ] Verification is executable, not "check that it works".
- [ ] Completion criteria are checkable.
- [ ] Failure modes include detection and remedy.
- [ ] Security considerations are specific to the task.
- [ ] Version-sensitive claims are dated or versioned.
- [ ] External references were actually consulted and are listed.
- [ ] Relative links resolve; supporting files are referenced.
- [ ] No placeholders, secrets, or unsafe recommendations.
- [ ] `python3 scripts/validate.py all --strict` passes (or every warning is justified in the PR).
- [ ] Registry and catalogue regenerated.

## 9. Common Rejection Reasons

1. Generic advice that could apply to any skill ("write clean code, add tests").
2. No verification procedure, or verification that a human must perform by inspection.
3. Copied documentation or blog content without attribution.
4. Fabricated or unverifiable claims.
5. One skill trying to cover three disciplines (split it).
6. Agent-specific assumptions baked into the portable core.
7. An example that does not compile/parse or that recommends an insecure default.
8. Missing trade-offs: presenting one tool or design as universally correct.
9. Placeholder sections or "TODO" content.
10. Near-duplicate of an existing skill instead of an improvement to it.

## 10. Validation Commands

```bash
python3 scripts/validate.py all            # offline suite
python3 scripts/validate.py all --strict   # warnings fail too
python3 scripts/validate.py links --external   # network link check
python3 scripts/build_registry.py --check
python3 scripts/generate_catalog.py --check
python3 -m unittest discover -s tests -t .
```

The validator proves structure, metadata, and mechanical consistency. It does not prove technical correctness - a knowledgeable reviewer does that, and the authoring guide is what they review against.
