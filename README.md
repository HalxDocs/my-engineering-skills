# Halx Engineering Skills

**An engineering knowledge system for software engineers and AI coding agents.**

Halx Engineering Skills is a curated library of portable [Agent Skills](https://agentskills.io) that teach agents *how to do engineering work*: investigate a codebase, design a system, debug a production issue, review a change, harden a service, run an incident, and decide with explicit trade-offs.

It is not a prompt pack. Every skill is expected to survive the question a serious engineering organisation would ask: **would we trust this as part of our internal engineering playbook?**

## What This Is

- A **portable** skill library in the Agent Skills format (`SKILL.md` + optional references, examples, checklists).
- **Validated**: structure, metadata, content quality, links, examples, duplicates, and security heuristics are checked automatically.
- **Generated where generation is safer**: the skill registry and catalogue are built from validated skill files, never hand-maintained copies.
- **Agent-first, human-usable**: written for AI coding agents such as OpenCode and Hermes Agent, and readable by the engineers who supervise them.
- **Honest**: no invented benchmarks, citations, endorsements, adoption statistics, or compliance claims.

## What This Is Not

- Not a certification. Using it does not make an organisation compliant with any standard or regulation.
- Not a replacement for language documentation, a security review, or engineering judgment.
- Not a single framework you must adopt wholesale. Each skill is independently useful.

## How to Use

The canonical skills live under `skills/`. Install them into the discovery path of your agent:

```bash
# OpenCode, current project
./scripts/install.sh --target opencode

# OpenCode, all projects
./scripts/install.sh --target opencode --global

# Hermes Agent
./scripts/install.sh --target hermes

# Any Agent Skills-compatible directory
./scripts/install.sh --target portable --dest /path/to/skills

# Preview, or install a subset
./scripts/install.sh --target opencode --dry-run
./scripts/install.sh --target opencode --skill go-concurrency --skill go-errors
```

The installer never overwrites existing skills unless `--force` is given, records what it owns in a manifest, and can uninstall only its own files. See [docs/INSTALLATION.md](docs/INSTALLATION.md), [docs/OPENCODE_SETUP.md](docs/OPENCODE_SETUP.md), and [docs/HERMES_SETUP.md](docs/HERMES_SETUP.md).

### Or point the agent at the checkout (no copying)

```jsonc
// opencode.jsonc
{ "skills": ["/absolute/path/to/my-engineering-skills/skills"] }
```

```yaml
# ~/.hermes/config.yaml
skills:
  external_dirs:
    - /absolute/path/to/my-engineering-skills/skills
```

### Or copy a single skill

```bash
cp -R skills/programming-languages/go/go-concurrency .opencode/skills/
```

Copy the whole directory (not just `SKILL.md`) so reference files travel with it.

### Then

1. Restart or reload your agent.
2. Describe your task in normal language - the agent sees each skill's name and description and loads the matching skill on demand (progressive disclosure; it does not load the whole library).
3. To force a skill: *"Use the code-review skill on this PR."*

### Verify

```bash
find .opencode/skills -name SKILL.md | sort   # files are where the agent looks
```

Then ask the agent: *"List the skills you can use, then load engineering-workflow."* If a skill does not appear, check the discovery path, that the file is named exactly `SKILL.md`, and that its frontmatter has a `description`.

## Skill Catalogue

<!-- catalog:start -->
**118 skill(s) across 19 domain(s).**

| Domain | Skills |
| --- | --- |
| Agent Engineering (`agent-engineering`) | 7 |
| Ai Ml Engineering (`ai-ml-engineering`) | 5 |
| Api Engineering (`api-engineering`) | 2 |
| Backend Engineering (`backend-engineering`) | 5 |
| Cloud Infrastructure (`cloud-infrastructure`) | 6 |
| Data Engineering (`data-engineering`) | 2 |
| Databases (`databases`) | 8 |
| Devops Sre (`devops-sre`) | 4 |
| Distributed Systems (`distributed-systems`) | 14 |
| Engineering Foundations (`engineering-foundations`) | 10 |
| Engineering Leadership (`engineering-leadership`) | 2 |
| Engineering Research (`engineering-research`) | 1 |
| Frontend Engineering (`frontend-engineering`) | 3 |
| Mobile Engineering (`mobile-engineering`) | 2 |
| Observability (`observability`) | 1 |
| Playbooks (`playbooks`) | 20 |
| Programming Languages (`programming-languages`) | 19 |
| Security Engineering (`security-engineering`) | 6 |
| Technical Writing (`technical-writing`) | 1 |

Browse the full catalogue in [docs/SKILL_CATALOG.md](docs/SKILL_CATALOG.md) or filter the machine-readable [registry/skills.json](registry/skills.json).
<!-- catalog:end -->

The full, filterable catalogue is in [docs/SKILL_CATALOG.md](docs/SKILL_CATALOG.md); the machine-readable registry is [registry/skills.json](registry/skills.json).

## Repository Layout

```text
skills/                 Canonical skill tree (portable Agent Skills format)
docs/                   Project documentation, audit, quality and security models
schemas/                JSON Schemas for skill frontmatter and the registry manifest
registry/               Generated skill registry (do not edit by hand)
scripts/                Validator, registry/catalogue generators, installer
tests/                  Unit tests and fixtures for the tooling
.github/workflows/      CI: validation, link checking, security, release
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the reasoning behind it.

## Quality

Run the full offline validation suite locally:

```bash
python3 scripts/validate.py all
python3 scripts/build_registry.py --check
python3 scripts/generate_catalog.py --check
python3 -m unittest discover -s tests -t .
```

Validation is necessary, not sufficient. [docs/QUALITY_MODEL.md](docs/QUALITY_MODEL.md) explains exactly what each gate proves and what still requires human technical review.

## Compatibility

The skills are **not tied to any one agent**. They use the portable Agent Skills format (`SKILL.md` + YAML frontmatter + adjacent files), so any agent that discovers skills that way can use them. Agent-specific metadata is optional and never required.

| Environment | Status | Notes |
| --- | --- | --- |
| OpenCode | Primary, documented | Discovers `SKILL.md` in `.opencode/skills`, `~/.config/opencode/skills`, and `.agents` / `.claude` compatibility paths. |
| Hermes Agent | Primary, documented | Uses `~/.hermes/skills/` or configured `skills.external_dirs`. |
| Other Agent Skills-compatible agents | Secondary | The portable frontmatter and layout are designed to work; behaviour depends on the host agent's discovery rules, which this project does not control. |
| Agents without a skills system | Manual | Point the agent at the `SKILL.md` file, paste it into context, or read it yourself - the content is plain Markdown. |

Check your agent's documentation for its discovery paths and frontmatter limits before assuming a skill will load.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/SKILL_AUTHORING_GUIDE.md](docs/SKILL_AUTHORING_GUIDE.md). Contributions are reviewed for technical accuracy, not only formatting.

## Security

See [SECURITY.md](SECURITY.md). Skills are instructions executed by agents; treat downloaded skills as code you run.

## License

[MIT](LICENSE) © 2026 HalxDocs.
