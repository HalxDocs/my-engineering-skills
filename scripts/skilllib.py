"""Shared library for the Halx Engineering Skills tooling.

Single source of truth for skill discovery, frontmatter parsing, and the
text heuristics used by the validator and generators. Standard library only
(plus PyYAML, which is required).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Iterator

try:
    import yaml
except ImportError as exc:  # pragma: no cover - dependency guard
    raise SystemExit(
        "PyYAML is required. Install dev dependencies with: "
        "python3 -m pip install -r requirements-dev.txt"
    ) from exc

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "skills"
REGISTRY_FILE = REPO_ROOT / "registry" / "skills.json"
CATALOG_FILE = REPO_ROOT / "docs" / "SKILL_CATALOG.md"
README_FILE = REPO_ROOT / "README.md"
VERSION_FILE = REPO_ROOT / "VERSION"

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SEMVER_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")

FRONTMATTER_DELIM = "---"

# Top-level frontmatter keys that are known/portable. Anything else is a
# warning rather than an error: agents are allowed to extend frontmatter.
KNOWN_FRONTMATTER_KEYS = {
    "name", "description", "license", "compatibility", "allowed-tools",
    "metadata", "version", "author", "platforms", "tags", "category",
}

# Placeholder markers that should never ship in a finished skill.
PLACEHOLDER_PATTERNS = [
    ("TBD", re.compile(r"\bTBD\b")),
    ("FIXME", re.compile(r"\bFIXME\b")),
    ("XXX", re.compile(r"\bXXX\b")),
    ("lorem ipsum", re.compile(r"lorem ipsum", re.IGNORECASE)),
    ("coming soon", re.compile(r"coming soon", re.IGNORECASE)),
    ("TODO line", re.compile(r"^\s*(?:[-*]\s*)?TODO\s*:?\s*$", re.MULTILINE)),
]

# High-confidence secret shapes: always an error, even in examples.
SECRET_PATTERNS = [
    ("private key block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----")),
    ("AWS access key id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("Stripe live key", re.compile(r"\bsk_live_[0-9A-Za-z]{20,}\b")),
]

# Lower-confidence patterns: warnings that a human should look at.
SUSPICIOUS_PATTERNS = [
    ("possible API key assignment", re.compile(r"(?i)\b(api[_-]?key|secret|token)\s*[:=]\s*['\"][A-Za-z0-9_\-]{16,}['\"]")),
    ("remote script piped to shell", re.compile(r"(?i)\b(curl|wget)\b[^\n|]*\|\s*(sudo\s+)?(bash|sh|zsh)\b")),
    ("recursive delete of root/home", re.compile(r"rm\s+-[a-zA-Z]*r[a-zA-Z]*f?\s+(/|~|\$HOME)(\s|$)")),
    ("world-writable permissions", re.compile(r"chmod\s+(-R\s+)?777\b")),
    ("shell eval", re.compile(r"\beval\s*\(")),
    ("prompt-injection phrase", re.compile(r"(?i)ignore (all )?(previous|prior) instructions")),
]

MARKDOWN_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
CODE_FENCE_RE = re.compile(r"^```([A-Za-z0-9_+-]*)\s*$", re.MULTILINE)


@dataclass
class Skill:
    """A discovered skill directory containing SKILL.md."""

    directory: Path
    frontmatter: dict[str, Any]
    body: str
    raw: str
    parse_error: str | None = None
    root: Path = SKILLS_DIR

    @property
    def rel_path(self) -> str:
        try:
            return self.directory.relative_to(REPO_ROOT).as_posix()
        except ValueError:
            try:
                return self.directory.relative_to(self.root).as_posix()
            except ValueError:
                return self.directory.as_posix()

    @property
    def name(self) -> str:
        value = self.frontmatter.get("name")
        return value if isinstance(value, str) else ""

    @property
    def description(self) -> str:
        value = self.frontmatter.get("description")
        return value if isinstance(value, str) else ""

    @property
    def halx(self) -> dict[str, Any]:
        metadata = self.frontmatter.get("metadata")
        if isinstance(metadata, dict) and isinstance(metadata.get("halx"), dict):
            return metadata["halx"]
        return {}

    @property
    def path_parts(self) -> tuple[str, ...]:
        """Path segments below the skills root (category, groups..., skill dir)."""
        return self.directory.relative_to(self.root).parts

    @property
    def category(self) -> str:
        parts = self.path_parts
        return parts[0] if parts else ""

    @property
    def subcategory(self) -> str | None:
        parts = self.path_parts
        middle = parts[1:-1]
        return "/".join(middle) if middle else None

    def files(self) -> list[str]:
        """All files in the skill directory, sorted, relative to it."""
        result = []
        for path in sorted(self.directory.rglob("*")):
            if path.is_file():
                result.append(path.relative_to(self.directory).as_posix())
        return result


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str, str | None]:
    """Parse leading YAML frontmatter.

    Returns (frontmatter, body, error). Frontmatter is required for skills.
    """
    if not text.startswith(FRONTMATTER_DELIM):
        return {}, text, "missing YAML frontmatter (file must start with '---')"
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != FRONTMATTER_DELIM:
        return {}, text, "frontmatter must start on the first line with '---'"
    end = None
    for index in range(1, len(lines)):
        if lines[index].strip() == FRONTMATTER_DELIM:
            end = index
            break
    if end is None:
        return {}, text, "unterminated YAML frontmatter (no closing '---')"
    raw_yaml = "".join(lines[1:end])
    body = "".join(lines[end + 1:])
    try:
        data = yaml.safe_load(raw_yaml)
    except yaml.YAMLError as exc:
        return {}, body, f"invalid YAML frontmatter: {exc}"
    if data is None:
        data = {}
    if not isinstance(data, dict):
        return {}, body, "frontmatter must be a YAML mapping"
    return data, body, None


def discover_skills(root: Path = SKILLS_DIR) -> list[Skill]:
    """Find every SKILL.md below root, skipping hidden directories."""
    if not root.exists():
        return []
    root = root.resolve()
    skills: list[Skill] = []
    for skill_md in sorted(root.rglob("SKILL.md")):
        rel_parts = skill_md.relative_to(root).parts
        if any(part.startswith(".") for part in rel_parts):
            continue
        text = skill_md.read_text(encoding="utf-8")
        frontmatter, body, error = parse_frontmatter(text)
        skills.append(
            Skill(
                directory=skill_md.parent,
                frontmatter=frontmatter,
                body=body,
                raw=text,
                parse_error=error,
                root=root,
            )
        )
    return skills


def read_version() -> str:
    if VERSION_FILE.exists():
        return VERSION_FILE.read_text(encoding="utf-8").strip()
    return "0.0.0"


def iter_code_blocks(markdown: str) -> Iterator[tuple[str, str]]:
    """Yield (language, code) for each fenced code block."""
    lines = markdown.splitlines()
    in_block = False
    lang = ""
    buffer: list[str] = []
    for line in lines:
        if line.startswith("```"):
            if not in_block:
                in_block = True
                lang = line[3:].strip().split()[0] if line[3:].strip() else ""
                buffer = []
            else:
                yield lang, "\n".join(buffer)
                in_block = False
                lang = ""
                buffer = []
            continue
        if in_block:
            buffer.append(line)
    # An unclosed fence is reported by the content validator, not silently dropped.


def extract_links(markdown: str) -> list[str]:
    return [match.group(1) for match in MARKDOWN_LINK_RE.finditer(markdown)]


def is_external_link(target: str) -> bool:
    return target.startswith(("http://", "https://"))


def normalize_body(body: str) -> str:
    """Normalise markdown for similarity comparison."""
    text = body.lower()
    text = re.sub(r"```.*?```", " ", text, flags=re.DOTALL)
    text = re.sub(r"[`*_#>\[\]()|]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def similarity(first: str, second: str) -> float:
    """0..1 similarity between two normalised bodies."""
    if not first or not second:
        return 0.0
    return SequenceMatcher(None, first.split(), second.split(), autojunk=False).ratio()


def count_lines(path: Path) -> int:
    try:
        return len(path.read_text(encoding="utf-8", errors="replace").splitlines())
    except OSError:
        return 0


def rel_posix(path: Path) -> str:
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def json_dump(data: Any) -> str:
    import json

    return json.dumps(data, indent=2, sort_keys=False, ensure_ascii=False) + "\n"
