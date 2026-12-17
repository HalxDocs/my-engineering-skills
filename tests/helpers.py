"""Shared helpers for the unittest suite (standard library only)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

VALID_BODY = """
# Fixture Skill

## Mission and Scope

This fixture exercises the validation pipeline end to end. It exists only in the
test suite and is never shipped to users. Its job is to be structurally valid so
that individual tests can mutate one property at a time and assert that the
validator notices the difference.

## When to Use

Use this fixture when testing structure, metadata, content, links, examples,
duplicate detection, or security scanning. When not to use it: as a template
for real skills - it is deliberately generic and has no engineering value.

## Required Inputs

- A temporary directory that the test owns.
- No network access and no external tools.

## Decision Guide

Choose the narrowest validator section that can observe the defect you are
testing. If a mutation is expected to trip several sections, assert on the
specific finding text instead of only the exit code. Prefer one mutation per
test so a failure identifies exactly which rule regressed.

## Workflow

1. Create the skill directory and SKILL.md with this body.
2. Apply exactly one mutation (frontmatter, heading, link, code block).
3. Run the validator against the temporary root.
4. Assert the exit code and, where useful, the captured output.
5. Remove nothing: the temporary directory is cleaned up by the test.

## Verification

Run `python3 scripts/validate.py all --skills-root <tmp>` and confirm the
expected exit code. A valid fixture must exit 0; a mutated fixture must exit 1
with a finding that names the mutated property.

## Common Mistakes

- Mutating two properties at once and attributing the failure to the wrong one.
- Asserting only the exit code when several rules could explain it.
- Letting a fixture drift away from the documented format.

## Security Considerations

- The fixture contains no secrets and executes nothing.
- Do not paste real credentials or private paths into fixtures.

## Completion Criteria

- [ ] The validator returns the expected exit code.
- [ ] The finding text identifies the mutated property.

## References

- https://example.com/agent-skills
"""


def make_skill(
    base: Path,
    name: str = "fixture-skill",
    description: str = "Exercise the validator end to end with a structurally valid fixture.",
    category: str = "engineering-foundations",
    group: str | None = None,
    body: str = VALID_BODY,
    extra_frontmatter: str = "",
) -> Path:
    """Create a structurally valid skill under a temporary skills root."""
    directory = base / category / group / name if group else base / category / name
    directory.mkdir(parents=True, exist_ok=True)
    frontmatter = (
        "---\n"
        f"name: {name}\n"
        f"description: {json.dumps(description)}\n"
        "license: MIT\n"
        "metadata:\n"
        "  halx:\n"
        f"    category: {category}\n"
        "    version: 0.1.0\n"
        "    maturity: reviewed\n"
        '    last_reviewed: "2026-01-01"\n'
        f"{extra_frontmatter}"
        "---\n"
    )
    (directory / "SKILL.md").write_text(frontmatter + body, encoding="utf-8")
    return directory
