# Project Audit

- **Project:** Halx Engineering Skills
- **Repository:** https://github.com/HalxDocs/my-engineering-skills
- **Audit date:** 2026-12-16
- **Auditor:** Principal engineering agent (SubQ Savant 1.4 via OpenCode)
- **Scope:** Local workspace `/home/halxdocs/Desktop/my-engineering-skills`, repository state, architecture, documentation, validation, security.

## 1. Current State

The local workspace contained **no files**, **no git repository**, and **no history** at the start of this audit. There was no README, no skills, no scripts, no CI configuration, and no remote configured in the working copy.

This means the project is a **greenfield build**, not a refactor. The audit therefore establishes a baseline and a set of risks to design against, rather than cataloguing existing defects.

Facts verified during the audit:

| Check | Result |
| --- | --- |
| Files in workspace | 0 |
| Git repository | Absent (`fatal: not a git repository`) |
| Remote | None configured locally |
| Python | 3.14.4, PyYAML 6.0.3 available, `jsonschema` absent |
| Go | `go` and `gofmt` available |

## 2. Existing Capabilities

None. No skills, tooling, documentation, registry, installer, or CI existed in the workspace.

What exists as *intent* (from the project brief) is substantial: a target capability map spanning engineering foundations, Go, TypeScript/JavaScript, distributed systems, backend, databases, APIs, cloud/DevOps, SRE, security, testing, performance, AI/agent engineering, data, frontend/mobile, and engineering leadership, plus company playbooks and an enterprise adoption system.

## 3. Missing Capabilities

Everything is missing today. Prioritised by dependency:

1. **Governance and documentation baseline** - README, contribution guide, security policy, code of conduct, license, roadmap, changelog.
2. **Skill format and conventions** - a portable Agent Skills layout that works unmodified in OpenCode and Hermes Agent, with metadata that is additive rather than required.
3. **Machine-readable schemas and registry** - generated from validated skill files so the catalogue cannot silently drift.
4. **Automated validation** - structure, metadata, content, links, examples, duplicates, quality heuristics, security scanning.
5. **CI quality gates** - offline validation on every change, network link checks separately, least-privilege permissions.
6. **Foundation skills** - the ten engineering-foundation skills that set the quality bar.
7. **Domain skills** - Go first, then distributed systems, backend/databases, TypeScript, infrastructure/SRE, security, AI/agent engineering, and the remaining domains.
8. **Playbooks, templates, standards, assessments** - the enterprise adoption layer.
9. **Installer** - dry-run, selective install, idempotent, manifest-tracked uninstall, agent-aware targets.

## 4. Architectural Problems

There is no architecture yet, but the brief's proposed layout contains risks that this build deliberately addresses:

| Risk | Decision |
| --- | --- |
| Two parallel skill trees (`.agents/skills/` and `skills/`) cause duplication and drift. | Use **one canonical tree** under `skills/`; the installer materialises it into each agent's discovery path. |
| A hand-maintained registry or catalogue goes stale silently. | Registry and catalogue are **generated** from validated `SKILL.md` files and checked for drift in CI. |
| Nine separate validator scripts duplicate parsing and drift apart. | One validator library with subcommands (`structure`, `metadata`, `content`, `links`, `examples`, `duplicates`, `security`, `quality`) plus thin orchestration. |
| Agent-specific fields (Hermes `metadata.hermes.*`, OpenCode `metadata.opencode/*`) make skills non-portable. | Core frontmatter stays portable (`name`, `description`, `license`, `metadata.halx.*`); agent-specific fields are optional add-ons. |
| Deep directory nesting breaks some agents' discovery limits. | Keep skill grouping shallow (validated: at most 3 levels below `skills/`); OpenCode searches up to six levels. |
| Empty directories create the appearance of completeness without content. | The validator rejects empty directories in the skill tree. |

## 5. Documentation Problems

No documentation exists. Going forward the project must avoid the common failure modes:

- Claims of adoption, benchmarks, or citations that were not verified.
- Agent-specific instructions presented as universal.
- Installation docs that assume one operating system or one agent.
- Documentation that duplicates the skills instead of pointing to the single source of truth.

External facts in this repository are sourced from primary documentation where web access was available during authoring. This audit verified OpenCode skill discovery paths against `opencode.ai/docs/skills` and Hermes Agent skill layout against `hermesagent.com/docs`.

## 6. Validation Problems

No validation exists. Without it, an Agent Skills repository fails in predictable ways:

- Broken frontmatter makes a skill silently undiscoverable.
- Relative links to reference files break when skills move.
- Code examples rot and are never executed.
- Skills are duplicated under different names.
- Secrets or unsafe shell commands enter examples.
- Generated registry/catalogue diverges from the source tree.
- Broad CI permissions expose the repository to supply-chain risk.

The validation system built in this milestone addresses each of these explicitly, and the `QUALITY_MODEL.md` documents what validation can and cannot prove.

## 7. Security Concerns

- **Secrets:** No secret material exists today. Secret scanning is part of validation and CI.
- **Untrusted content:** Skills are instructions loaded by agents; examples and repository text must be treated as untrusted. Skills must never instruct agents to exfiltrate data, disable safety controls, or run unverified remote scripts.
- **Installer safety:** The installer must not overwrite user skills, must track what it wrote, and must only uninstall its own files.
- **CI permissions:** Workflows default to `contents: read`; write permissions only in the release workflow scoped to the job that needs them.
- **Supply chain:** Third-party GitHub Actions are pinned to immutable commit SHAs where they are used; dev dependencies are minimal and auditable.
- **Agent tool boundaries:** Skills that teach agent engineering must explicitly cover prompt injection and permission boundaries.

## 8. Recommended Implementation Sequence

| Milestone | Scope | Acceptance criteria |
| --- | --- | --- |
| M0 | Audit, governance docs, repository skeleton | Audit committed; README, CONTRIBUTING, SECURITY, LICENSE, CoC, roadmap, changelog present |
| M1 | Skill schemas, registry, validator, catalogue generator, CI | `validate.py` passes on the tree; registry and catalogue regenerable and drift-checked; workflows use read-only permissions |
| M2 | Ten foundation skills | Each passes validation, includes activation guidance, workflow, verification, failure modes, completion criteria |
| M3 | Go engineering (first set) | Fundamentals, errors, concurrency, testing, HTTP services; examples syntactically valid; runnable examples where provided |
| M4 | Distributed systems | Concepts with failure scenarios and operational consequences |
| M5+ | Backend/databases, TypeScript, infra/SRE, security, AI/agent, remaining domains, playbooks, adoption | As defined in `ROADMAP.md` |

## 9. Known Limitations

- The remote repository was not cloned; this audit reflects the local workspace only.
- No external research beyond the two integration checks above was performed *for the audit itself*; domain research happens per skill as it is authored.
- No claim is made that the repository is complete or certified. It is an actively built engineering library.

## 10. Conclusion

The project starts from zero. The correct first move is not volume but foundations: a portable convention, generated metadata, executable validation, honest documentation, and a small number of excellent skills. That is the sequence this repository now follows.
