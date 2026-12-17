# Installation

## Requirements

- **Installer:** `bash` (Linux, macOS, WSL, or Git Bash on Windows), plus standard utilities (`find`, `sed`, `awk`, `sort`, `diff`, `cp`). No network access, no sudo, no Python.
- **Validation / generation (optional):** Python 3.10+ and PyYAML (`python3 -m pip install -r requirements-dev.txt`).
- **Agent:** OpenCode, Hermes Agent, or any Agent Skills-compatible agent.

Windows is supported through WSL or Git Bash for the installer. The skills themselves are plain files and work anywhere the agent runs.

## Quick Install

```bash
git clone https://github.com/HalxDocs/my-engineering-skills.git
cd my-engineering-skills

# OpenCode, current project
./scripts/install.sh --target opencode

# OpenCode, all projects
./scripts/install.sh --target opencode --global

# Hermes Agent
./scripts/install.sh --target hermes

# Any Agent Skills-compatible directory
./scripts/install.sh --target portable --dest /opt/shared-skills
```

## What the Installer Does

1. Validates that the source skill tree exists and contains skills.
2. Copies the selected skill directories into the destination, preserving their category layout.
3. Records every installed file in `<destination>/.halx-skills-manifest`.
4. Refuses to overwrite an existing skill directory that differs unless `--force` is given.
5. Never deletes anything it does not own.

It is idempotent: re-running the same installation reports the skills as unchanged.

## Options

| Option | Behaviour |
| --- | --- |
| `--target opencode\|hermes\|portable` | Discovery target. Default `opencode`. |
| `--global` | OpenCode only: install to `~/.config/opencode/skills` instead of `./.opencode/skills`. |
| `--dest PATH` | Explicit destination skills root. Required for `portable`, optional otherwise. |
| `--skill NAME` | Install one skill; repeatable. Default: all. |
| `--all` | Explicitly install all (the default). |
| `--list` | List available skills and exit. |
| `--dry-run` | Print every action; write nothing. |
| `--force` | Overwrite existing, differing skill directories. |
| `--uninstall` | Remove files recorded in the manifest (respects `--skill`). |
| `--help` | Full usage text. |

Examples:

```bash
./scripts/install.sh --list
./scripts/install.sh --target opencode --dry-run
./scripts/install.sh --target opencode --skill go-concurrency --skill engineering-workflow
./scripts/install.sh --target hermes --dry-run --force
./scripts/install.sh --target opencode --uninstall --skill go-concurrency
./scripts/install.sh --target opencode --uninstall   # remove everything it installed
```

## Default Destinations

| Target | Destination |
| --- | --- |
| `opencode` (project) | `$PWD/.opencode/skills` |
| `opencode --global` | `${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills` |
| `hermes` | `$HOME/.hermes/skills` |
| `portable` | `--dest` (required) |

OpenCode also discovers compatibility paths (`.agents/skills`, `.claude/skills`). Installing into `.opencode/skills` is preferred because it is the documented native location. See [OPENCODE_SETUP.md](OPENCODE_SETUP.md) and [HERMES_SETUP.md](HERMES_SETUP.md).

## Manual Installation

If you prefer not to run a script, copy any skill directory into a discovery path:

```bash
cp -R skills/programming-languages/go/go-concurrency .opencode/skills/
```

You then own updates and removal yourself. The installer exists to make that safe and repeatable, not to make skills depend on it.

## Updating

```bash
git pull
./scripts/install.sh --target opencode --force
```

`--force` replaces skills that changed. Skills that are unchanged are reported and left alone.

## Uninstalling

```bash
./scripts/install.sh --target opencode --uninstall
```

Only files listed in the manifest are removed, and only directories left empty by that removal are cleaned up. Anything the user added to those folders is preserved (the directory simply stays).

## Verification

```bash
./scripts/install.sh --list
./scripts/install.sh --target opencode --dry-run   # should report everything unchanged after install
find .opencode/skills -name SKILL.md | sort
```

Then start your agent and ask it to use one of the skills, or check its skill listing.

## Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `skills source not found` | Running outside a full checkout | `cd` into the repository root. |
| `no SKILL.md files found` | Incomplete download | Re-clone; check `skills/`. |
| Skill exists but differs, install skipped | Local edits or older version | Inspect the diff, then `--force` if you want the repository version. |
| Agent does not see a skill | Wrong discovery path or agent cache | Verify the path for your agent; restart/reload the agent. |
| Uninstall says no manifest | Skills were copied manually or by another tool | Remove them manually; the installer will not touch files it did not record. |
| `refusing unsafe destination` | `--dest /` or `$HOME` | Choose a skills directory, not a home/root directory. |
| Permission denied | Destination not writable | Choose a writable `--dest` or fix ownership; do not use sudo blindly. |

## Security Notes

- Review skills before installing them into an agent that has tool access. See [SECURITY_MODEL.md](SECURITY_MODEL.md).
- The installer never fetches remote content and never executes skill contents.
- Keep the manifest if you want provenance for later audits.
