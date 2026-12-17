# Validation Report

- **Date:** 2026-12-17
- **Commit:** repository `main` at the time of writing
- **Scope:** offline validation suite, external link check, example verification, agent compatibility

This report records what was actually executed. Anything not executed is listed as a gap, not implied.

## 1. Offline validation suite

```bash
python3 scripts/validate.py all
```

| Result | Value |
| --- | --- |
| Skills validated | 118 |
| Errors | 0 |
| Warnings | 11 (advisory review prompts: security-pattern mentions in examples, two optional-section notes) |
| Verdict | PASSED |

The warnings are heuristics for recommendations a human should confirm, not suppressed findings. `--strict` is intentionally not a CI gate yet.

## 2. Tooling tests

```bash
python3 -m unittest discover -s tests -t .
```

| Result | Value |
| --- | --- |
| Tests | 31 |
| Failures | 0 |
| Verdict | OK |

Covers frontmatter parsing, link extraction, similarity, the validator's rule families through its CLI, and installer dry-run/idempotency/overwrite-protection/uninstall-safety.

## 3. Generated-file drift

```bash
python3 scripts/build_registry.py --check
python3 scripts/generate_catalog.py --check
```

Both report up to date. CI fails if either is stale.

## 4. External link check (network)

```bash
python3 scripts/validate.py links --external
```

| Result | Value |
| --- | --- |
| Broken links | 0 |
| Unreachable / bot-protected | 0 |
| Verdict | PASSED |

Limitations: a link can be reachable today and change content tomorrow; this proves reachability on the check date, nothing about what the page says. The checker treats 401/403/405/429 and 5xx as warnings (bot protection / transient), and 404/410 as errors.

## 5. Example verification inventory

Verified by compiling or executing in this environment:

| Example | Method | Location |
| --- | --- | --- |
| Go worker pool with shutdown | `go run -race` | `go-concurrency` |
| Go HTTP server | build, curl matrix, SIGTERM shutdown | `go-http-services` |
| Go table test | `go test -race` | `go-testing` |
| Go CLI skeleton | `go run` with args | `go-cli` |
| Go DB helpers / security helpers / config / queue / build info | `gofmt` + `go vet` | respective skills |
| Go benchmarks | `go test -bench` + pprof output | `go-profiling` |
| TypeScript type modelling | `tsc --strict --noEmit` | `typescript-engineering` |
| Python order store | `python -m py_compile` + execution | `python-engineering` |
| JavaScript boundary parser | `node --test` | `javascript-engineering` |
| JSON/YAML/shell examples | parsed / `bash -n` | validator (per skill) |

**Not verified:** Rust, Java, Dart/Flutter, Kotlin and other language snippets - no toolchain is installed in this environment. The skills state this explicitly. Container/Kubernetes/Terraform examples were not executed (no Docker, cluster, or cloud account here); YAML manifests are parse-checked where the validator checks them.

## 6. Agent compatibility

| Environment | Structural | Behavioural |
| --- | --- | --- |
| OpenCode | Discovery paths verified against `opencode.ai/docs/skills` (2026-12-16); nested grouping within its six-level limit; portable frontmatter | **Not run** - requires an OpenCode session with these skills installed |
| Hermes Agent | `~/.hermes/skills` and `skills.external_dirs` verified against `hermesagent.com/docs` (2026-12-16); frontmatter is a compatible superset | **Not run** - requires a Hermes installation |
| Portable Agent Skills | Layout is `SKILL.md` + adjacent files; installer tested | Activation depends on the host agent |

Behavioural validation means activation accuracy and execution quality per agent/model, as described in `assessments/skill-validation/SKILL_VALIDATION.md`. It cannot be claimed from this environment and is the main outstanding evidence gap.

## 7. Known Gaps

- Behavioural skill validation per agent/model has not been performed.
- No independent human technical review has been recorded; maturity labels reflect the authoring review pass.
- Warnings remain (advisory sections).
- Some language/ecosystem examples are unverified snippets (stated in their skills).
- CI workflows are defined but have not run on GitHub from this workspace (no remote configured).
