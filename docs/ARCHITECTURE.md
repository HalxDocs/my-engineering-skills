# Architecture

This document explains how Halx Engineering Skills is structured and why. It is the reference for maintainers adding skills, domains, tooling, or agent integrations.

## 1. Goals and Constraints

| Goal | Consequence for the design |
| --- | --- |
| Portable across agents | Skills use the Agent Skills format (`SKILL.md` + YAML frontmatter). No agent-specific field is required. |
| Useful to individual skills | Each skill is self-contained; consuming one never requires adopting a framework. |
| Adoptable by companies | Everything is installable into standard discovery paths, auditable, and removable. |
| Trustworthy | Metadata is generated from the source of truth; claims are validated where automation is possible and reviewed where it is not. |
| Maintainable | One canonical tree, one shared tooling library, deterministic generation. |
| Honest | No empty directories, no invented registry entries, no unverified claims presented as facts. |

## 2. The Canonical Skill Tree

There is exactly **one** copy of every skill, under `skills/`:

```text
skills/
├── engineering-foundations/          # foundation skills
│   └── engineering-workflow/
│       └── SKILL.md
└── programming-languages/
    └── go/
        └── go-concurrency/
            ├── SKILL.md
            └── references/           # optional, only when it adds value
```

The path below `skills/` encodes the domain:

- **First segment** = category (`engineering-foundations`, `programming-languages`, ...).
- **Middle segments** = grouping/subcategory (`go`, `postgresql`, ...).
- **Last segment** = skill id, and it must equal the frontmatter `name`.

Agents do not consume this tree directly. `scripts/install.sh` materialises it into an agent's discovery directory, preserving the category layout so browsing stays intuitive.

### Why one tree instead of `.agents/skills/` plus `skills/`

Two parallel trees inevitably drift: a fix lands in one copy and not the other, and consumers disagree about which is authoritative. One tree plus an installer gives every consumer the same bytes and keeps a single source of truth. The installer records what it wrote, so installed copies can be audited and removed.

## 3. Skill Anatomy

A skill is a directory containing `SKILL.md`. Optional adjacent material:

| Directory | Purpose |
| --- | --- |
| `references/` | Deep reference material loaded on demand (decision guides, failure catalogues). |
| `examples/` | Good/bad examples, runnable fixtures where practical. |
| `checklists/` | Completion, review, or incident checklists. |
| `scripts/` | Helper scripts the skill explicitly invokes. |

Supporting files are **not** loaded automatically. `SKILL.md` must reference them with relative paths, and the validator checks those links. Add directories only when they carry distinct value - the validator rejects empty directories.

## 4. Data Flow

```text
skills/**/SKILL.md
        │
        ▼
scripts/validate.py          structure, metadata, content, links, examples,
        │                    duplicates, quality, security
        ▼
scripts/build_registry.py    registry/skills.json   (machine-readable)
scripts/generate_catalog.py  docs/SKILL_CATALOG.md + README summary (human-readable)
        │
        ▼
CI drift checks              generated files must match the tree exactly
```

Generated files are committed so consumers can use them without running Python, and CI fails when they are stale. Nothing downstream is hand-maintained.

## 5. Tooling

```text
scripts/
├── skilllib.py          shared discovery, frontmatter parsing, heuristics
├── validate.py          validator with section subcommands
├── build_registry.py    registry generator + --check drift mode
├── generate_catalog.py  catalogue generator + --check drift mode
└── install.sh           agent-aware installer with manifest-tracked uninstall
```

`skilllib.py` is the single place that defines what a skill is: discovery, frontmatter parsing, path-derived category, and text normalisation. Validators and generators must import it rather than reimplementing these rules.

The validator is one program with sections instead of nine near-identical scripts. This keeps parsing and path rules consistent; each section can still run alone (`python3 scripts/validate.py metadata`) and CI can run them independently.

## 6. Naming Conventions

- Directories and skill ids: lowercase kebab-case, `^[a-z0-9]+(-[a-z0-9]+)*$`, at most 64 characters.
- Skill id = directory name = frontmatter `name`.
- Categories are nouns or noun phrases: `programming-languages`, `distributed-systems`, `security-engineering`.
- File names inside skills: lowercase kebab-case (`.md`), descriptive rather than numbered.
- No `v2`, `final`, `new`, `old` suffixes. Use git for history.

## 7. Frontmatter Model

Portable core (required):

```yaml
name: go-concurrency
description: Design, review, and debug concurrent Go with bounded resources.
```

Portable extensions (optional): `license`, `compatibility`, `allowed-tools`, `metadata`.

Halx metadata lives under `metadata.halx` and is additive:

```yaml
metadata:
  halx:
    category: programming-languages
    subcategory: go
    version: 0.1.0
    maturity: reviewed
    language: go
    tags: [go, concurrency, goroutines]
    agents: [opencode, hermes, agent-skills]
    last_reviewed: "2026-12-16"
    references:
      - https://go.dev/doc/
```

Agent-specific extensions (for example `metadata.hermes.*`) are permitted but never required. See `schemas/skill.schema.json`.

## 8. Agent Integration Model

Facts below were verified against the vendors' documentation on 2026-12-16. They are time-sensitive; re-verify before relying on them.

**OpenCode** discovers `SKILL.md` from:

- Project: `.opencode/skills`, plus compatibility paths `.claude/skills` and `.agents/skills`.
- Global: `~/.config/opencode/skills`, plus `~/.claude/skills` and `~/.agents/skills`.
- Additional roots via the `skills` array in `opencode.json`.
- Nested `SKILL.md` files are allowed inside grouping directories (up to six levels below the source root), but a directory containing `SKILL.md` is treated as one skill and is not searched further.

**Hermes Agent** uses `~/.hermes/skills/` as its primary skills directory and can scan additional roots through `skills.external_dirs` in `~/.hermes/config.yaml`. Its frontmatter is a superset of the Agent Skills format (`version`, `author`, `platforms`, `metadata.hermes.*`).

The repository therefore targets the intersection and documents the union: portable frontmatter, shallow grouping, and an installer that copies into whatever root the agent reads.

## 9. Extension Points

**Add a domain:** create `skills/<domain>/<skill>/SKILL.md`. No registry edit is needed; regeneration handles it. Update `ROADMAP.md` if it is a major capability.

**Add an agent target:** extend `--target` in `install.sh`, document its verified discovery paths in `docs/`, and add a row to the compatibility table in `README.md`. Keep the portable core unchanged.

**Add a validation rule:** implement it in `validate.py` (or `skilllib.py` if shared), add a unit test with a fixture, and document the rule in `QUALITY_MODEL.md`.

## 10. Design Decisions

| Decision | Alternatives considered | Rationale |
| --- | --- | --- |
| One canonical tree + installer | Dual trees; symlinks | No drift; works on Windows and over network shares where symlinks fail. |
| Generated registry and catalogue | Hand-maintained index | Staleness becomes a CI failure instead of silent rot. |
| Python stdlib + PyYAML tooling | Node, Rust, heavy frameworks | Minimal supply chain; contributors and CI already have Python; PyYAML is the only runtime dependency. |
| One validator with sections | Nine scripts | Shared parsing, consistent errors, lower maintenance. |
| Warnings separated from errors | Binary pass/fail | Heuristics should inform review, not block honest work; `--strict` is available when a team wants it. |
| Path-derived category | Free-form metadata only | Prevents category drift; metadata is cross-checked against the path. |

## 11. Non-Goals

- A custom runtime or loader. Skills must remain usable by any Agent Skills-compatible agent.
- Storing agent configuration or credentials in the repository.
- Certifying organisations. The maturity assessments are self-assessment tools, not audits.
