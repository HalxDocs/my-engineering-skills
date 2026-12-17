# FAQ

**Is this a prompt pack?**
No. The unit here is a skill: an operational procedure with activation rules, a workflow, verification, failure modes, security considerations, and completion criteria. Skills are meant to be executed, not quoted.

**Which agents are supported?**
OpenCode and Hermes Agent are primary; any Agent Skills-compatible environment is a secondary target. The core format is portable, and agent-specific metadata is optional. See [OPENCODE_SETUP.md](OPENCODE_SETUP.md) and [HERMES_SETUP.md](HERMES_SETUP.md).

**Do I need Python to use the skills?**
No. Installation is a bash script. Python is only needed to validate or regenerate the repository's metadata and catalogue.

**Do I have to install everything?**
No. `--skill NAME` installs a subset, and every skill is independently useful. You can also point an agent at the `skills/` directory directly.

**What does the installer change on my machine?**
It copies skill directories into the destination and writes one manifest file recording what it installed. It never overwrites without `--force`, and `--uninstall` removes only manifest-owned files. See [INSTALLATION.md](INSTALLATION.md).

**Is this certified or compliant with SOC 2 / ISO 27001 / OWASP?**
No. It is engineering guidance, not an audit or certification. Nothing here guarantees compliance with any standard or regulation, and no certification is claimed.

**How do you know the skills are correct?**
Automated validation proves structure and mechanical consistency; technical correctness is reviewed by knowledgeable people against primary sources, and each skill's maturity and `last_reviewed` date reflect that evidence. Validation cannot prove semantic correctness - see [QUALITY_MODEL.md](QUALITY_MODEL.md).

**Are the benchmarks or statistics real?**
There are no performance benchmarks or adoption statistics in this library that were not independently verifiable. If a number appears in a skill, it is either computed in front of you or sourced and cited. Never trust a number without its source.

**Why is there a registry and a catalogue?**
They make skills discoverable by tools and humans. Both are generated from the validated skill tree, so they cannot silently drift; CI fails if they are stale.

**Can my company adopt only part of it?**
Yes. Skills are independent, and the adoption materials are designed for subsets: a team can start with code review and testing, or an agent platform can consume the registry. See `ROADMAP.md` for the adoption-layer status.

**Is AI used to author the skills?**
Skills are drafted and maintained with AI assistance under maintainer direction, then reviewed. That is a process fact, not a quality claim - the evidence for quality is the review trail, validation, and whether the guidance works, not who typed it.

**How are skills updated?**
`git pull`, then re-run the installer with `--force`, or use an external directory for live updates. `CHANGELOG.md` records user-visible changes, and `VERSIONING.md` defines compatibility.

**Can I contribute a skill?**
Yes - read [CONTRIBUTING.md](../CONTRIBUTING.md) and [SKILL_AUTHORING_GUIDE.md](SKILL_AUTHORING_GUIDE.md). Quality bar first, volume second.

**Why is a directory named `programming-languages/go/go-concurrency` so deep?**
The path encodes category and subcategory, which the registry and catalogue use for filtering. The validator caps depth so it stays compatible with agents' discovery limits.

**Does it work on Windows?**
The skills are plain files and work anywhere the agent runs. The installer needs bash: use WSL or Git Bash.

**What is the license?**
MIT. See [LICENSE](../LICENSE).
