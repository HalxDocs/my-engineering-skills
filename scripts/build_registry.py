#!/usr/bin/env python3
"""Build registry/skills.json from validated skill files.

The registry is generated, never hand-edited. `--check` verifies that the
committed registry matches the current skill tree (used by CI for drift).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from skilllib import (  # noqa: E402
    REGISTRY_FILE,
    REPO_ROOT,
    Skill,
    discover_skills,
    json_dump,
    read_version,
)

DEFAULT_AGENTS = ["opencode", "hermes", "agent-skills"]


def build_entry(skill: Skill) -> dict:
    halx = skill.halx
    return {
        "id": skill.name,
        "name": skill.name,
        "description": skill.description,
        "category": skill.category,
        "subcategory": skill.subcategory,
        "path": skill.rel_path,
        "version": halx.get("version") or read_version(),
        "maturity": halx.get("maturity") or "draft",
        "language": halx.get("language"),
        "tags": halx.get("tags") or [],
        "agents": halx.get("agents") or DEFAULT_AGENTS,
        "files": skill.files(),
        "references": halx.get("references") or [],
        "last_reviewed": halx.get("last_reviewed"),
    }


def build_manifest(skills: list[Skill]) -> dict:
    entries = [build_entry(skill) for skill in skills]
    entries.sort(key=lambda entry: entry["id"])
    ids = [entry["id"] for entry in entries]
    if len(ids) != len(set(ids)):
        raise SystemExit("Duplicate skill ids detected; run scripts/validate.py metadata first.")
    return {
        "schema_version": "1",
        "library": {
            "name": "halx-engineering-skills",
            "version": read_version(),
            "license": "MIT",
        },
        "skills": entries,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the skill registry.")
    parser.add_argument("--check", action="store_true", help="Fail if the committed registry is stale.")
    parser.add_argument("--output", type=Path, default=REGISTRY_FILE)
    args = parser.parse_args(argv)

    skills = discover_skills()
    if not skills:
        print("No skills found under skills/. Nothing to register.", file=sys.stderr)
        return 1

    manifest = build_manifest(skills)
    generated = json_dump(manifest)

    if args.check:
        if not args.output.exists():
            print(f"MISSING {args.output.relative_to(REPO_ROOT).as_posix()}: run scripts/build_registry.py", file=sys.stderr)
            return 1
        current = args.output.read_text(encoding="utf-8")
        if current != generated:
            print(f"STALE {args.output.relative_to(REPO_ROOT).as_posix()}: run scripts/build_registry.py", file=sys.stderr)
            for index, (old, new) in enumerate(zip(current.splitlines(), generated.splitlines()), start=1):
                if old != new:
                    print(f"  first difference at line {index}:\n  - {old}\n  + {new}", file=sys.stderr)
                    break
            return 1
        print(f"OK {args.output.relative_to(REPO_ROOT).as_posix()} is up to date ({len(manifest['skills'])} skills)")
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(generated, encoding="utf-8")
    print(f"Wrote {args.output.relative_to(REPO_ROOT).as_posix()} with {len(manifest['skills'])} skill(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
