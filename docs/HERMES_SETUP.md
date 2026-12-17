# Hermes Agent Setup

This guide targets Hermes Agent as documented at <https://hermesagent.com/docs/> (verified 2026-12-16). Hermes is compatible with the agentskills.io open standard, so the portable skills in this repository need no modification.

## 1. Where Hermes Looks for Skills

- Primary directory: `~/.hermes/skills/` - the source of truth. Skills are organised by category: `~/.hermes/skills/<category>/<skill>/SKILL.md`.
- Additional roots: configured under `skills.external_dirs` in `~/.hermes/config.yaml`. This is the recommended way to use this repository without copying.

Supporting files (`references/`, `examples/`, `scripts/`, ...) live next to `SKILL.md` inside the skill directory.

## 2. Install

### Option A - copy into the primary directory

```bash
./scripts/install.sh --target hermes
```

This installs to `~/.hermes/skills/` preserving categories. The manifest at `~/.hermes/skills/.halx-skills-manifest` records what was installed so it can be removed cleanly:

```bash
./scripts/install.sh --target hermes --uninstall
```

### Option B - scan this repository as an external directory (recommended for development)

Edit `~/.hermes/config.yaml`:

```yaml
skills:
  external_dirs:
    - /home/<you>/src/my-engineering-skills/skills
```

Restart or reload Hermes. Updates are then just `git pull` in the repository. Paths support `~` and `${VAR}` expansion per the Hermes documentation.

## 3. Frontmatter Compatibility

Hermes recognises the Agent Skills fields and adds optional ones:

```yaml
---
name: go-concurrency
description: Design, review, and debug concurrent Go with bounded resources.
version: 1.0.0            # optional, Hermes-specific
author: HalxDocs         # optional
license: MIT
platforms: [linux, macos] # optional OS gate
metadata:
  hermes:                # optional agent-specific namespace
    tags: [go, concurrency]
    category: programming-languages
---
```

The skills in this repository ship the portable subset (`name`, `description`, `license`, `metadata.halx.*`). Hermes accepts them as-is; you can add `metadata.hermes.*` locally if you want Hermes-specific tagging, but such edits will be overwritten by `--force` reinstalls.

Note on descriptions: Hermes' own bundled-skill contribution standards ask for descriptions of at most 60 characters. This library targets the portable format (up to 1024) and keeps descriptions concise; if you enforce the 60-character rule in your fork, shorten `description` and re-run validation.

## 4. How Skills Are Selected

Hermes uses progressive disclosure: only the name and description are visible until the agent loads the skill. Conditional activation can be controlled with `metadata.hermes.requires_toolsets`, `requires_tools`, `fallback_for_toolsets`, and `fallback_for_tools` (see the creating-skills guide). Write descriptions with that in mind.

## 5. Verify

1. Confirm the files:

   ```bash
   find ~/.hermes/skills -name SKILL.md | sort | head
   # or, for external dirs:
   find /path/to/my-engineering-skills/skills -name SKILL.md | sort | head
   ```

2. Reload Hermes.
3. Ask it to load a skill by id, e.g. `engineering-workflow`.
4. Check the Hermes skill listing (see the user guide) if it does not appear.

## 6. Update and Remove

- External directory: `git pull`.
- Copied install: `git pull && ./scripts/install.sh --target hermes --force`.
- Removal: `./scripts/install.sh --target hermes --uninstall` (or delete the external dir entry).

## 7. Security Notes

- Hermes' Skills Hub applies quarantine and scanning to skills installed through it. Copying files directly (as this installer does) bypasses that pipeline - review the skills you install, exactly as you would review code.
- Keep `~/.hermes/skills` and the repository outside world-writable locations.
- Skills instruct an agent with tool access. Run Hermes with the least privileges the task needs.

## 8. Troubleshooting

| Problem | Cause | Fix |
| --- | --- | --- |
| Skills not listed | Wrong directory or config not reloaded | Check `~/.hermes/config.yaml`, restart Hermes. |
| Frontmatter ignored | YAML syntax error | `python3 scripts/validate.py metadata` in this repo; fix the frontmatter. |
| Supporting file missing | Copied only `SKILL.md` | Copy the whole skill directory or use the installer. |
| Duplicate skill names | Two sources define the same id | Remove one; keep external dirs unique. |

## 9. References

- Hermes Agent documentation: <https://hermesagent.com/docs/>
- Skills system: <https://hermesagent.com/docs/user-guide/features/skills>
- Creating skills: <https://hermesagent.com/docs/developer-guide/creating-skills>
