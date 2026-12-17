# Versioning

## 1. What Is Versioned

| Artifact | Version source | Scheme |
| --- | --- | --- |
| The library as a whole | `VERSION` file | Semantic Versioning |
| Each skill | `metadata.halx.version` in its frontmatter | Semantic Versioning |
| Registry manifest | `schema_version` in `registry/skills.json` | Integer, bumped on breaking format change |
| Skill frontmatter schema | `$id` / git history of `schemas/skill.schema.json` | Follows the library release |

## 2. Library Versioning (SemVer)

Given `MAJOR.MINOR.PATCH`:

- **MAJOR**: a skill id is removed or renamed, required frontmatter fields change, registry `schema_version` changes incompatibly, or installation layout changes in a way that breaks existing installs.
- **MINOR**: new skills or domains, new optional metadata, new tooling capabilities, backwards-compatible documentation.
- **PATCH**: technical corrections, typo fixes, link repairs, validator fixes that do not change conventions.

**Pre-1.0 caveat:** while the library is `0.x`, breaking changes may ship in a MINOR release. Read `CHANGELOG.md` before upgrading a pinned install. Once `1.0.0` is released, the strict SemVer rules above apply.

## 3. Skill Versioning

Each skill versions independently. A skill's MAJOR bump means an agent that relied on the old instructions could do something materially different (changed workflow, removed safety gate, renamed referenced files). Adding a section or fixing a factual error is usually MINOR/PATCH.

Update `last_reviewed` when content is actually re-verified, not merely edited.

## 4. Maturity States

Separate from versions:

| State | Meaning |
| --- | --- |
| `draft` | Written; not fully reviewed. |
| `reviewed` | Reviewed against primary sources; examples inspected. |
| `stable` | Used in practice; no known correctness issues. |
| `deprecated` | Superseded; a replacement is documented. |

The five-level *organisational* maturity model (adoption assessments) is unrelated to a skill's state. Do not conflate them.

## 5. Deprecation

1. Mark `maturity: deprecated` and add a prominent note with the replacement.
2. Keep the skill for at least one MINOR release.
3. Record the removal in `CHANGELOG.md` and `ROADMAP.md`.
4. Remove in a MAJOR release (or a MINOR release while pre-1.0, announced in the changelog).

## 6. Compatibility Matrix

Agent compatibility is documented in `README.md` and per-agent setup guides. Compatibility claims are re-verified against official documentation when a release is prepared, because agent behaviour changes independently of this project. A passing install is not proof that every skill activates well in every agent.

## 7. Release Process

1. Ensure `main` is green: validation, tests, registry/catalogue drift checks.
2. Update skill versions and `last_reviewed` where content changed.
3. Update `CHANGELOG.md` from git history (grouped Added/Changed/Fixed/Security/Deprecated).
4. Bump `VERSION` according to the rules above.
5. Regenerate registry and catalogue; commit.
6. Tag `v<VERSION>`; the release workflow verifies and publishes artifacts.
7. Announce changes that affect installed users (renames, removals, install layout).

## 8. Changelog Discipline

Every user-visible change gets an entry. "User-visible" includes: new or changed skills, renamed ids, changed validation rules that may break contributions, installer behaviour, registry format, and compatibility changes. Internal refactors without behaviour change can be omitted or grouped.

## 9. Pinning and Upgrades

Consumers should pin a git tag or commit for reproducible installs. Upgrading:

```bash
git fetch --tags && git checkout v<version>
./scripts/install.sh --target opencode --force   # only after reading the changelog
```

The installer's `--force` is deliberate: it is the only way to replace changed skills, and it never touches skills it does not own.
