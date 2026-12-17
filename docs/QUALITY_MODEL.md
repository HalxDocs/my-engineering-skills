# Quality Model

A skill can be well-formed and still be wrong. This document separates what the repository proves automatically from what requires human judgment, so nobody mistakes a green CI run for technical correctness.

## 1. Quality Dimensions

| Dimension | Question | Proved by |
| --- | --- | --- |
| Structural validity | Is the skill discoverable with the right shape? | `validate.py structure metadata` |
| Technical correctness | Is the guidance true for the stated versions and context? | Expert review against primary sources |
| Example verification | Do the code examples parse/compile/run? | `validate.py examples`, `examples/` fixtures, CI toolchains |
| Security review | Does the skill avoid teaching unsafe defaults or enabling injection? | `validate.py security`, human threat review |
| Documentation quality | Can an agent execute it without guessing? | Content rules, review against the authoring guide |
| Operational usefulness | Did it actually help on a real task? | Field reports, maintainer usage |

## 2. What Automation Proves

`python3 scripts/validate.py all` checks:

- Every skill has a parseable `SKILL.md` with required frontmatter.
- Names match directories, are unique, and are kebab-case.
- Descriptions are present, bounded, and not duplicated.
- `metadata.halx` agrees with the path (`category`, `subcategory`) and uses valid enums/dates.
- Required sections exist, code fences are balanced, and placeholder markers are absent.
- Local markdown links resolve and stay inside the repository.
- JSON examples parse; shell examples pass `bash -n`; complete Go files pass `gofmt -e`; Python blocks compile.
- No two skills are near-duplicates by body similarity.
- Heuristics for vague descriptions, bloated skills, unreferenced references, and unsafe recommendations.
- High-confidence secret patterns across the repository, plus dangerous-command patterns in skills.

CI additionally checks registry and catalogue drift, runs unit tests, checks external links (network workflow), and runs dependency/secret/static security checks.

## 3. What Automation Does Not Prove

- That a claim is **true**. Regexes cannot verify PostgreSQL isolation semantics.
- That an example is **correct**, only that it is syntactically valid (unless it is executed).
- That a recommendation fits **your** context: scale, compliance, team, budget.
- That a skill is **complete** for an unusual edge case.
- That an external source still exists (offline) or still says the same thing (links can pass and content can change).
- That a skill is free of **subtle prompt injection** or manipulative instructions. Reviewers read skills as code.

Treat a passing validator as a floor.

## 4. Evidence Levels

Use these labels in reviews and in the maturity field:

| Level | Meaning |
| --- | --- |
| `draft` | Written, not yet verified beyond structure. |
| `reviewed` | Read end-to-end by a knowledgeable reviewer; claims checked against cited sources; examples inspected. |
| `stable` | Reviewed, used on real tasks, and no known correctness issues; version-sensitive claims dated. |
| `deprecated` | Superseded; kept for compatibility with a documented replacement. |

Promotion requires evidence, not optimism:

- `draft → reviewed`: full review against the authoring guide checklist.
- `reviewed → stable`: at least one real-world use recorded (issue, PR, field report, or maintainer task) with no unresolved correctness defect.
- `stable → deprecated`: a replacement exists and the deprecation is documented in `CHANGELOG.md` and the skill itself.

## 5. Quality Report Template

For a release or a large skill batch, report each dimension explicitly:

```markdown
## Quality report - <scope> - <date>

### Structural validity
- Command: python3 scripts/validate.py all
- Result: PASS (N skills, N errors, N warnings)
- Warnings: <count and justification>

### Technical correctness
- Skills reviewed: N/N
- Reviewers: <who/what process>
- Sources checked: <primary sources>
- Open issues: <none | list>

### Example verification
- JSON parsed: N; shell syntax: N; Go files parsed: N; Python compiled: N
- Executed examples: N (where: <CI job / local>)
- Skipped: N (reason)

### Security review
- Secret scan: clean / findings
- Dangerous patterns: N warnings, all justified?
- Workflow permissions: read-only by default; write scopes: release only

### Documentation quality
- Authoring checklist applied to N/N skills
- Known gaps: <list>

### Verdict
- Release readiness: <yes/no> because <evidence>
```

## 6. Meaningful vs Vanity Metrics

Meaningful: validated skill count by domain, error rate found in review, broken-link rate over time, examples actually executed, number of domains with at least one reviewed skill, time to fix reported defects, adoption reports with specifics.

Not evidence of quality: commit count, stars, file count, lines written, "100% coverage" of prose by regexes, number of agents claimed compatible.

## 7. Review Process

1. Author runs the full offline suite.
2. A reviewer checks technical accuracy against primary sources, executes examples where practical, and reads security-relevant sections adversarially.
3. Review findings are addressed or explicitly deferred in the PR.
4. Maintainer merges and regenerates registry/catalogue.
5. Maturity is updated only when the evidence exists.
