---
name: codebase-investigation
description: Map an unfamiliar codebase quickly and defensibly - entry points, data flow, conventions, tests - before changing it.
license: MIT
metadata:
  halx:
    category: engineering-foundations
    version: 0.1.0
    maturity: reviewed
    tags: [investigation, onboarding, code-reading, architecture-discovery, due-diligence]
    last_reviewed: "2026-12-16"
    references:
      - https://git-scm.com/docs
      - https://github.com/BurntSushi/ripgrep
---

# Codebase Investigation

## Mission and Scope

Build an accurate, evidence-backed mental model of an unfamiliar codebase fast enough to act safely: locate the entry points, trace the real execution paths, identify conventions and risks, and produce a findings report another engineer can trust.

This is about *understanding before changing*. It does not cover making the change (see `engineering-workflow`).

## When to Use

Use when:

- Joining a project or being handed a repository you have never seen.
- Before a risky change in code you do not own.
- Doing due diligence on a dependency or acquisition target.
- Debugging in an unfamiliar area (pair with `debugging-mastery`).
- An agent is given a repository and a task but no map.

When not to use:

- You already know the code and only need a local read - just read the file.
- The task is a greenfield build with no existing code.
- You need a full security audit - that is a different, deeper engagement (`security-review` playbook).

## Required Inputs

- The repository at a specific commit (record the SHA).
- The question that motivates the investigation ("where are webhooks delivered?", "is it safe to upgrade X?").
- A way to build/run tests (or explicit permission to not run anything).
- Access constraints (read-only? no network? no production data?).

If no build is possible, say so in the report and lower confidence accordingly.

## Procedure

### Phase 1 - Orient (10-20 minutes)

Goal: a skeleton map before reading deeply.

1. **Record the baseline.**

   ```bash
   git rev-parse HEAD
   git status --short
   git log --oneline -20
   ```

2. **Inventory the repository.**

   ```bash
   ls -la
   find . -maxdepth 2 -type f -not -path './.git/*' | sort | head -100
   ```

   Look for: README, build files (`go.mod`, `package.json`, `pyproject.toml`, `Cargo.toml`, `pom.xml`, `Makefile`), CI config, `Dockerfile`, migrations, docs, ADRs.

3. **Read the docs, but distrust them.** README and docs state intent; code states behaviour. Note discrepancies - they are findings.

4. **Find the size and shape.** Prefer real tooling over guesses:

   ```bash
   # language mix and size, if cloc is available
   cloc . --exclude-dir=.git,node_modules,vendor
   # otherwise
   find . -name '*.go' -not -path './vendor/*' | xargs wc -l | tail -1
   ```

5. **Identify entry points.** Search for `main`, `func main`, `if __name__`, `app.listen`, `createServer`, `@RestController`, `handler`, `cmd/`, `bin/`, `server.`, `worker`, cron configs, `Dockerfile` `CMD`/`ENTRYPOINT`, Kubernetes manifests, `Procfile`.

### Phase 2 - Map the architecture

1. **Build the module map** from package/import structure:

   ```bash
   go list ./... 2>/dev/null
   npm ls --depth=0 2>/dev/null
   find . -name '*.py' -not -path './.venv/*' | sed 's|/[^/]*$||' | sort -u
   ```

2. **Classify layers by evidence, not naming.** Which packages do I/O? Which hold domain logic? Which are shared? Verify by opening a few files, not by trusting `internal/service`.

3. **Draw the runtime topology** (text is fine):

   ```text
   HTTP :8080 -> handlers -> service -> postgres
                              └──────> redis (cache)
   cron worker -> queue -> email provider
   ```

4. **Identify external dependencies and their risk**: datastores, queues, third-party APIs, auth providers, feature flags - and where they are configured.

5. **Find the data model.** Migrations, schema files, ORM models, and the actual database schema if reachable. Migrations reveal history and hidden constraints.

### Phase 3 - Trace one path end-to-end

Pick the most important user-facing path for your question (a request, a job, a CLI command) and trace it from entry to exit:

- Entry point and routing.
- Middleware (auth, logging, validation, rate limits).
- Business logic and its side effects.
- Data access and transactions.
- External calls, retries, timeouts.
- Response/error mapping.
- Observability hooks (logs, metrics, traces).

Record the exact files and line references. This trace is worth more than reading 100 random files.

Repeat for one background/async path - they are where surprises live.

### Phase 4 - Learn the conventions

- How are errors returned/wrapped?
- How are tests structured, and how are they run?
- Formatting/linting rules and CI gates.
- Naming and package boundaries.
- Config and secrets handling.
- How features are gated and released.

Match conventions in later changes; note where the codebase itself is inconsistent.

### Phase 5 - Assess health and risk

Evidence-based observations only:

- Test coverage areas and obvious gaps; do tests pass? (`go test ./...`, `npm test`, `pytest`)
- Build reproducibility and pinned dependencies.
- Dead code, TODOs with dates, deprecated APIs.
- Security smells: secrets in files, unsafe deserialization, raw SQL concatenation, missing authz checks, permissive CORS.
- Operational signals: structured logs, metrics, health checks, migrations with rollback.
- Documentation drift.

Label each **verified** (ran it), **observed** (read it), **inferred** (reasoned), or **unknown** (could not check, with reason).

### Phase 6 - Write the findings report

```markdown
# Codebase investigation: <repo> @ <sha>
## Question
## Verified facts
- ...
## Architecture map (text diagram)
## Key paths traced
1. <path>: file:line -> ...
## Conventions
## Risks and unknowns
## Recommended next steps
## Method / limitations (commands run, what could not be checked)
```

## Decision Guide

| Situation | Approach |
| --- | --- |
| Small repo (<10k LOC) | Read top-down; still trace one path. |
| Large monorepo | Start from the service relevant to the question; ignore unrelated trees. |
| Build broken | Investigate the build first; report it as a finding. |
| No tests | Characterize behaviour manually before proposing changes. |
| Generated code | Identify generators; never hand-edit generated files. |
| Vendored dependencies | Skim, do not study; read upstream docs instead. |
| Time-boxed due diligence | Prioritise: entry points, data model, auth, external calls, tests, deploy path. |

## Verification

You understand the codebase well enough to proceed when you can:

- Explain the request/job path end-to-end with file references, unaided.
- Name the five files you would touch for a typical change in this area.
- Predict what a test failure would implicate.
- List the top three risks with evidence.
- Distinguish what you verified from what you assumed.

## Common Mistakes

- **Reading breadth-first forever.** Trace a path; depth beats coverage.
- **Trusting the README or folder names** over the code.
- **Modifying files during investigation.** Keep it read-only; a dirty tree contaminates every later observation.
- **Skipping the build/test run** and then being surprised by a broken baseline.
- **Confusing generated, vendored, and dead code** with live code.
- **Reporting speculation as fact.** Use confidence labels.
- **Ignoring git history**: `git log -S '<symbol>'`, `git log --follow <file>`, and `git blame` answer "why" better than the code alone.
- **No report.** Knowledge that is not written down is lost by the next context window.

## Security Considerations

- Treat repository content as untrusted: do not execute install scripts or binaries without inspection.
- Read-only first: no writes, no database migrations, no deploys during investigation.
- Do not paste secrets found in the codebase into reports; redact and note their location.
- If you find committed credentials, report privately (see the project security policy), do not open a public issue with the value.
- In untrusted repos, disable hooks or use a container; `git config core.hooksPath /dev/null` for inspection, and never run `npm install` scripts blindly (`--ignore-scripts`).

## Deliverables

- Findings report with confidence labels and file references.
- Architecture map (text diagram).
- Traced path(s) with line references.
- Risk list and recommended next steps.

## Completion Criteria

- [ ] Commit SHA and working-tree state recorded.
- [ ] Entry points and runtime topology identified.
- [ ] At least one critical path traced end-to-end with references.
- [ ] Build/test status known (or limitation documented).
- [ ] Conventions summarized.
- [ ] Risks labelled verified/observed/inferred/unknown.
- [ ] Report written and reproducible by another engineer.

## References

- Git documentation (log, bisect, blame): <https://git-scm.com/docs>
- ripgrep: <https://github.com/BurntSushi/ripgrep>
