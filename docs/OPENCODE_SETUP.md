# OpenCode Setup

This guide targets OpenCode as documented at <https://opencode.ai/docs/skills/> (verified 2026-12-16). Check the official docs if your OpenCode version behaves differently - discovery paths have changed between releases.

## 1. Where OpenCode Looks for Skills

| Scope | Locations |
| --- | --- |
| Project | `.opencode/skills`, `.claude/skills` (compatibility), `.agents/skills` (compatibility) |
| Global | `~/.config/opencode/skills`, `~/.claude/skills` (compatibility), `~/.agents/skills` (compatibility) |
| Extra sources | Any path or HTTP catalogue in the `skills` array of `opencode.json` / `opencode.jsonc` |

Rules worth knowing:

- A directory containing `SKILL.md` is **one skill**. OpenCode does not search inside it for more skills.
- Grouping directories are allowed: `skills/teams/release/SKILL.md` is valid (up to six levels below the source root).
- The skill **ID comes from the path**, not from frontmatter. `skills/go-concurrency/SKILL.md` has id `go-concurrency`; frontmatter `name` is only a display label.
- Project sources are searched from the current directory upward to the filesystem root.
- If two sources define the same id, the later source in precedence wins. Project `.opencode/skills` overrides global.

## 2. Install

From the repository:

```bash
# Current project only
./scripts/install.sh --target opencode

# Every project for this user
./scripts/install.sh --target opencode --global

# Only some skills
./scripts/install.sh --target opencode --skill engineering-workflow --skill go-concurrency
```

This copies skills into `.opencode/skills/` (or the global path) preserving categories, e.g.:

```text
.opencode/skills/
├── .halx-skills-manifest
├── engineering-foundations/
│   └── engineering-workflow/
│       └── SKILL.md
└── programming-languages/
    └── go/
        └── go-concurrency/
            └── SKILL.md
```

If you keep this repository somewhere permanent, you can point OpenCode at it instead of copying:

```jsonc
// opencode.jsonc
{
  "$schema": "https://opencode.ai/config.json",
  "skills": [
    "/home/<you>/src/my-engineering-skills/skills"
  ]
}
```

Relative paths in `skills` resolve from the OpenCode working directory - not from the config file - so prefer absolute paths for shared checkouts.

## 3. Control Which Skills Are Advertised

Skills are advertised to the model by id, name, and description. You can restrict them:

```jsonc
{
  "permissions": [
    { "action": "skill", "resource": "*", "effect": "allow" },
    { "action": "skill", "resource": "go-*", "effect": "allow" },
    { "action": "skill", "resource": "internal-*", "effect": "deny" }
  ]
}
```

Rules run in order; the last matching rule wins. Per-agent rules go under `agents.<id>.permissions`.

To hide a skill from automatic advertisement but keep it loadable by id, set in its frontmatter:

```yaml
metadata:
  opencode/autoinvoke: false
```

(Our skills do not set this by default; they are meant to be discoverable.)

## 4. Verify

1. Confirm the files exist:

   ```bash
   find .opencode/skills -name SKILL.md | sort
   ```

2. Start (or restart) OpenCode in the project.
3. Ask: "List the skills you can use, then load engineering-workflow."
4. If a skill is missing, check, in order: the file is named exactly `SKILL.md`; the path is one of the discovery locations; the frontmatter has a `description`; the id is not shadowed by a later source.

## 5. Update and Remove

```bash
git pull
./scripts/install.sh --target opencode --force
./scripts/install.sh --target opencode --uninstall            # all owned skills
./scripts/install.sh --target opencode --uninstall --skill go-concurrency
```

## 6. Troubleshooting

| Problem | Cause | Fix |
| --- | --- | --- |
| Skill not listed | No `description` in frontmatter | Add one; OpenCode only advertises described skills. |
| Wrong skill loads | Duplicate id from another source | Rename or remove the shadowed copy; remember project beats global. |
| Skill loads but references fail | Supporting files missing after a manual copy | Copy the whole skill directory, not just `SKILL.md`. |
| Changes not picked up | Agent cache / not restarted | Restart OpenCode. |
| Permission denied on load | `skill` permission rule | Adjust `permissions` for the agent. |

## 7. References

- OpenCode skills documentation: <https://opencode.ai/docs/skills/>
- OpenCode configuration: <https://opencode.ai/docs/config/>
