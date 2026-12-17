#!/usr/bin/env python3
"""Validate the Halx Engineering Skills repository.

Subcommands:
    structure   Layout, naming, nesting, file sizes
    metadata    Frontmatter, required fields, path/metadata agreement
    content     Required sections, placeholders, fences, thin content
    links       Local markdown links (external with --external)
    examples    Parse/compile checks for fenced code blocks
    duplicates  Near-duplicate skills and descriptions
    quality     Heuristics for vague, bloated, or unsafe guidance
    security    Secret and dangerous-command scanning
    all         Everything above except external links (offline-safe)

Exit codes: 0 pass, 1 validation errors, 2 tooling/dependency failure.
Warnings never fail unless --strict is given.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlparse
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))

from skilllib import (  # noqa: E402
    DATE_RE,
    KNOWN_FRONTMATTER_KEYS,
    NAME_RE,
    PLACEHOLDER_PATTERNS,
    REPO_ROOT,
    SECRET_PATTERNS,
    SEMVER_RE,
    SKILLS_DIR,
    SUSPICIOUS_PATTERNS,
    Skill,
    discover_skills,
    extract_links,
    is_external_link,
    iter_code_blocks,
    normalize_body,
    rel_posix,
    similarity,
)

MAX_SKILL_DEPTH = 4  # skills/<category>/<group>/<group>/<skill> is the limit
MAX_SKILL_LINES = 1200
MAX_FILE_BYTES = 5 * 1024 * 1024
WARN_FILE_BYTES = 1024 * 1024

REQUIRED_SECTIONS = [
    ("activation guidance", lambda headings, body: any("when to" in h for h in headings)),
    ("explicit non-activation guidance", lambda headings, body: "when not to" in body.lower()),
    ("execution workflow", lambda headings, body: any(("workflow" in h or "procedure" in h) for h in headings)),
    ("verification procedure", lambda headings, body: any("verif" in h for h in headings)),
    ("completion criteria", lambda headings, body: any(
        ("completion" in h or "quality gate" in h or "definition of done" in h) for h in headings
    )),
    ("failure modes / anti-patterns", lambda headings, body: any(
        any(word in h for word in ("mistake", "anti-pattern", "antipattern", "failure mode", "pitfall"))
        for h in headings
    )),
    ("security considerations", lambda headings, body: any("secur" in h for h in headings)),
]
RECOMMENDED_SECTIONS = [
    ("deliverables", lambda headings, body: any("deliverable" in h for h in headings)),
    # A fenced code block counts as an example: many skills show examples inline.
    ("examples", lambda headings, body: any("example" in h for h in headings) or "```" in body),
]


@dataclass
class Finding:
    level: str  # "error" | "warning"
    section: str
    message: str


class Reporter:
    def __init__(self) -> None:
        self.findings: list[Finding] = []

    def error(self, section: str, message: str) -> None:
        self.findings.append(Finding("error", section, message))

    def warn(self, section: str, message: str) -> None:
        self.findings.append(Finding("warning", section, message))

    def errors(self, section: str | None = None) -> int:
        return sum(1 for f in self.findings if f.level == "error" and (section is None or f.section == section))

    def warnings(self, section: str | None = None) -> int:
        return sum(1 for f in self.findings if f.level == "warning" and (section is None or f.section == section))

    def dump_section(self, section: str) -> None:
        for finding in self.findings:
            if finding.section == section:
                label = "ERROR" if finding.level == "error" else "WARN "
                print(f"  {label} {finding.message}")


# --------------------------------------------------------------------------
# structure
# --------------------------------------------------------------------------

def check_structure(skills: list[Skill], reporter: Reporter, root: Path = SKILLS_DIR) -> None:
    section = "structure"
    if not root.exists():
        reporter.error(section, f"{rel_posix(root)} does not exist")
        return
    if not skills:
        reporter.error(section, f"no SKILL.md files found under {rel_posix(root)}")

    for path in sorted(root.rglob("*")):
        rel = rel_posix(path)
        if path.is_symlink():
            try:
                resolved = path.resolve()
                resolved.relative_to(REPO_ROOT.resolve())
            except ValueError:
                reporter.error(section, f"{rel}: symlink escapes the repository")
            continue
        if path.is_dir():
            name = path.name
            if any(part.startswith(".") for part in path.relative_to(root).parts):
                reporter.warn(section, f"{rel}: hidden directory in the skill tree")
                continue
            if name != "skills" and not NAME_RE.match(name):
                reporter.error(section, f"{rel}: directory name must be lowercase kebab-case")
            try:
                if not any(path.iterdir()):
                    reporter.error(section, f"{rel}: empty directory")
            except OSError:
                reporter.error(section, f"{rel}: unreadable directory")
        elif path.is_file():
            if path.name in {".DS_Store", "Thumbs.db"} or path.suffix in {".pyc", ".swp"}:
                reporter.error(section, f"{rel}: forbidden artifact ({path.name})")
            size = path.stat().st_size
            if size > MAX_FILE_BYTES:
                reporter.error(section, f"{rel}: {size} bytes exceeds the {MAX_FILE_BYTES} byte limit")
            elif size > WARN_FILE_BYTES:
                reporter.warn(section, f"{rel}: large file ({size} bytes) - consider splitting it")

    seen: dict[str, str] = {}
    for skill in skills:
        rel = skill.rel_path
        parts = skill.path_parts
        if len(parts) > MAX_SKILL_DEPTH:
            reporter.error(section, f"{rel}: nested {len(parts)} levels deep (max {MAX_SKILL_DEPTH})")
        key = skill.directory.name.lower()
        if key in seen:
            reporter.error(section, f"{rel}: duplicate skill id '{key}' (also at {seen[key]})")
        seen[key] = rel
        # A skill directory must not contain another skill: some agents do not
        # search inside a directory that already has SKILL.md.
        for child in skill.directory.rglob("SKILL.md"):
            if child.parent != skill.directory:
                reporter.error(
                    section,
                    f"{rel}: contains a nested skill at {rel_posix(child.parent)} "
                    "(skills must not nest inside other skills)",
                )

    # Loose files in grouping directories are usually mistakes.
    for directory in sorted(root.rglob("*")):
        if not directory.is_dir() or directory in {s.directory for s in skills}:
            continue
        if any(child.is_dir() and (child / "SKILL.md").exists() for child in directory.iterdir()):
            continue
        loose = [c for c in directory.iterdir() if c.is_file() and not c.name.startswith(".")]
        if loose:
            reporter.warn(
                section,
                f"{rel_posix(directory)}: grouping directory contains loose files "
                f"({', '.join(c.name for c in loose[:3])})",
            )


# --------------------------------------------------------------------------
# metadata
# --------------------------------------------------------------------------

def check_metadata(skills: list[Skill], reporter: Reporter) -> None:
    section = "metadata"
    names: dict[str, str] = {}
    descriptions: dict[str, str] = {}
    today = None
    try:
        from datetime import date

        today = date.today()
    except Exception:  # pragma: no cover
        pass

    for skill in skills:
        rel = skill.rel_path
        if skill.parse_error:
            reporter.error(section, f"{rel}: {skill.parse_error}")
            continue
        fm = skill.frontmatter

        name = fm.get("name")
        if not isinstance(name, str) or not name.strip():
            reporter.error(section, f"{rel}: missing required string field 'name'")
        else:
            if len(name) > 64 or not NAME_RE.match(name):
                reporter.error(section, f"{rel}: name '{name}' must be lowercase kebab-case, 1-64 chars")
            if name != skill.directory.name:
                reporter.error(
                    section, f"{rel}: name '{name}' must match directory name '{skill.directory.name}'"
                )
            if name.lower() in names:
                reporter.error(section, f"{rel}: duplicate skill name '{name}' (also {names[name.lower()]})")
            names[name.lower()] = rel

        description = fm.get("description")
        if not isinstance(description, str) or not description.strip():
            reporter.error(section, f"{rel}: missing required string field 'description'")
        else:
            if len(description) < 20:
                reporter.error(section, f"{rel}: description is too short to guide activation ({len(description)} chars)")
            if len(description) > 1024:
                reporter.error(section, f"{rel}: description exceeds 1024 characters ({len(description)})")
            if description.lower() in descriptions:
                reporter.error(
                    section,
                    f"{rel}: duplicate description (also {descriptions[description.lower()]})",
                )
            descriptions[description.lower()] = rel

        for key in fm:
            if key not in KNOWN_FRONTMATTER_KEYS:
                reporter.warn(section, f"{rel}: unknown top-level frontmatter key '{key}' (allowed, but check for typos)")

        metadata = fm.get("metadata")
        if metadata is not None and not isinstance(metadata, dict):
            reporter.error(section, f"{rel}: 'metadata' must be a mapping")
            metadata = None
        halx = skill.halx

        if halx:
            category = halx.get("category")
            if category is not None and category != skill.category:
                reporter.error(
                    section,
                    f"{rel}: metadata.halx.category '{category}' does not match path category '{skill.category}'",
                )
            subcategory = halx.get("subcategory")
            if subcategory is not None and subcategory != skill.subcategory:
                reporter.error(
                    section,
                    f"{rel}: metadata.halx.subcategory '{subcategory}' does not match path subcategory "
                    f"'{skill.subcategory or ''}'",
                )
            version = halx.get("version")
            if version is not None and (not isinstance(version, str) or not SEMVER_RE.match(version)):
                reporter.error(section, f"{rel}: metadata.halx.version must be semver (got {version!r})")
            maturity = halx.get("maturity")
            if maturity is not None and maturity not in {"draft", "reviewed", "stable", "deprecated"}:
                reporter.error(section, f"{rel}: metadata.halx.maturity {maturity!r} is not one of draft/reviewed/stable/deprecated")
            tags = halx.get("tags")
            if tags is not None and (
                not isinstance(tags, list) or not all(isinstance(t, str) for t in tags)
            ):
                reporter.error(section, f"{rel}: metadata.halx.tags must be a list of strings")
            agents = halx.get("agents")
            if agents is not None and (
                not isinstance(agents, list)
                or not all(a in {"opencode", "hermes", "agent-skills"} for a in agents)
            ):
                reporter.error(section, f"{rel}: metadata.halx.agents must be a subset of opencode/hermes/agent-skills")
            reviewed = halx.get("last_reviewed")
            if reviewed is not None:
                if not isinstance(reviewed, str) or not DATE_RE.match(reviewed):
                    reporter.error(section, f"{rel}: metadata.halx.last_reviewed must be YYYY-MM-DD")
                elif today is not None:
                    from datetime import date

                    try:
                        reviewed_date = date.fromisoformat(reviewed)
                    except ValueError:
                        reporter.error(section, f"{rel}: metadata.halx.last_reviewed is not a valid date")
                    else:
                        if reviewed_date > today:
                            reporter.warn(section, f"{rel}: last_reviewed {reviewed} is in the future")
                        elif (today - reviewed_date).days > 365:
                            reporter.warn(section, f"{rel}: last reviewed {reviewed} - content may be stale")
            references = halx.get("references")
            if references is not None:
                if not isinstance(references, list) or not all(
                    isinstance(r, str) and r.startswith(("http://", "https://")) for r in references
                ):
                    reporter.error(section, f"{rel}: metadata.halx.references must be a list of http(s) URLs")


# --------------------------------------------------------------------------
# content
# --------------------------------------------------------------------------

def check_content(skills: list[Skill], reporter: Reporter) -> None:
    section = "content"
    missing_references = 0
    for skill in skills:
        rel = skill.rel_path
        if skill.parse_error:
            reporter.error(section, f"{rel}: cannot validate content without parseable frontmatter")
            continue
        body = skill.body
        if len(body.strip()) < 1200:
            reporter.error(section, f"{rel}: body is too thin ({len(body.strip())} chars, minimum 1200)")
        line_count = len(body.splitlines())
        if line_count > MAX_SKILL_LINES:
            reporter.warn(
                section,
                f"{rel}: SKILL.md is {line_count} lines - move deep reference material to adjacent files",
            )
        headings = [h.strip().lower() for h in re.findall(r"^#{2,6}\s+(.+)$", body, re.MULTILINE)]
        for label, predicate in REQUIRED_SECTIONS:
            if not predicate(headings, body):
                reporter.error(section, f"{rel}: missing required {label} (see docs/SKILL_AUTHORING_GUIDE.md)")
        for label, predicate in RECOMMENDED_SECTIONS:
            if not predicate(headings, body):
                reporter.warn(section, f"{rel}: recommended section missing: {label}")
        # Only require a References section when the frontmatter cites sources and
        # the body does not link them inline.
        if (
            skill.halx.get("references")
            and not any("reference" in h for h in headings)
            and not re.search(r"https?://", body)
        ):
            missing_references += 1

        fence_count = len(re.findall(r"^```", body, re.MULTILINE))
        if fence_count % 2 != 0:
            reporter.error(section, f"{rel}: unbalanced code fences ({fence_count} fence markers)")

        for label, pattern in PLACEHOLDER_PATTERNS:
            for match in pattern.finditer(body):
                line = body[: match.start()].count("\n") + 1
                reporter.error(section, f"{rel}:{line}: placeholder content '{label}'")

        if re.search(r"(?i)\bas an ai\b", body):
            reporter.warn(section, f"{rel}: meta-commentary about being an AI ('as an AI') - write operational instructions instead")

        for match in re.finditer(r"(/home/[A-Za-z0-9._-]+|/Users/[A-Za-z0-9._-]+|[A-Z]:\\\\Users\\\\)", body):
            line = body[: match.start()].count("\n") + 1
            reporter.warn(section, f"{rel}:{line}: machine-specific path '{match.group(0)}' - use a placeholder")

        # Heading hierarchy jumps (## -> ####) outside code blocks.
        in_fence = False
        previous_level = 0
        for raw_line in body.splitlines():
            if raw_line.startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            heading = re.match(r"^(#{2,6})\s+", raw_line)
            if heading:
                level = len(heading.group(1))
                if previous_level and level > previous_level + 1:
                    reporter.warn(section, f"{rel}: heading hierarchy jumps from h{previous_level} to h{level}")
                previous_level = level

    if missing_references:
        reporter.warn(
            section,
            f"{missing_references} skill(s) cite references in frontmatter but have no References section "
            "or inline links (advisory; sources remain available in the registry)",
        )


# --------------------------------------------------------------------------
# links
# --------------------------------------------------------------------------

def _local_target(skill: Skill, target: str) -> Path | None:
    clean = unquote(target.split("#", 1)[0].split("?", 1)[0])
    if not clean or clean.startswith(("mailto:", "tel:")):
        return None
    if clean.startswith("/"):
        return Path("/") / clean.lstrip("/")  # absolute: flagged by caller
    return skill.directory / clean


def check_links(skills: list[Skill], reporter: Reporter, external: bool = False, base: Path | None = None) -> None:
    section = "links"
    base = (base or REPO_ROOT).resolve()
    external_targets: dict[str, str] = {}
    for skill in skills:
        rel = skill.rel_path
        markdown_files = [skill.directory / "SKILL.md"] + sorted(skill.directory.rglob("*.md"))
        seen_files: set[Path] = set()
        for md_file in markdown_files:
            if md_file in seen_files:
                continue
            seen_files.add(md_file)
            try:
                text = md_file.read_text(encoding="utf-8")
            except OSError as exc:
                reporter.error(section, f"{rel_posix(md_file)}: cannot read ({exc})")
                continue
            for target in extract_links(text):
                if target.startswith("#"):
                    continue
                if is_external_link(target):
                    external_targets.setdefault(target, rel_posix(md_file))
                    continue
                resolved = _local_target(skill, target)
                if resolved is None:
                    continue
                if target.startswith("/"):
                    reporter.error(section, f"{rel_posix(md_file)}: absolute link '{target}' - use a relative path")
                    continue
                try:
                    resolved.resolve().relative_to(base)
                except ValueError:
                    reporter.error(section, f"{rel_posix(md_file)}: link '{target}' escapes the repository")
                    continue
                if not resolved.exists():
                    reporter.error(section, f"{rel_posix(md_file)}: broken link '{target}'")

    if external and external_targets:
        urls = sorted(external_targets)
        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(lambda url: (url, _check_url(url)), urls))
        for url, (status, note) in outcomes:
            where = external_targets[url]
            if status is None or status >= 500 or status in {401, 403, 405, 429}:
                reporter.warn(section, f"{where}: {url} -> {note} (not treated as a hard failure)")
            else:
                reporter.error(section, f"{where}: {url} -> {note}")


def _check_url(url: str, timeout: float = 15.0) -> tuple[int | None, str]:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None, "not an http(s) URL"
    headers = {"User-Agent": "halx-engineering-skills-link-checker/1.0 (+https://github.com/HalxDocs/my-engineering-skills)"}
    for method in ("HEAD", "GET"):
        try:
            request = Request(url, method=method, headers=headers)
            with urlopen(request, timeout=timeout) as response:  # noqa: S310 - documented link check
                return response.status, f"HTTP {response.status}"
        except HTTPError as exc:
            if method == "HEAD" and exc.code in {403, 405, 429, 400}:
                continue
            return exc.code, f"HTTP {exc.code}"
        except (URLError, TimeoutError, OSError) as exc:
            if method == "HEAD":
                continue
            return None, f"{type(exc).__name__}: {exc}"
    return None, "unreachable"


# --------------------------------------------------------------------------
# examples
# --------------------------------------------------------------------------

def check_examples(skills: list[Skill], reporter: Reporter) -> None:
    section = "examples"
    counts = {"blocks": 0, "checked": 0, "skipped": 0}
    bash = shutil.which("bash")
    gofmt = shutil.which("gofmt")

    for skill in skills:
        rel = skill.rel_path
        body = skill.body
        line_cursor = 0
        for lang, code in iter_code_blocks(body):
            counts["blocks"] += 1
            language = lang.lower()
            if language == "json":
                counts["checked"] += 1
                try:
                    json.loads(code)
                except json.JSONDecodeError as exc:
                    reporter.error(section, f"{rel}: invalid JSON example ({exc})")
            elif language in {"yaml", "yml"}:
                counts["checked"] += 1
                try:
                    import yaml

                    yaml.safe_load(code)
                except Exception as exc:  # noqa: BLE001 - report any YAML failure
                    reporter.warn(section, f"{rel}: YAML example does not parse ({type(exc).__name__}: {exc})")
            elif language in {"bash", "sh", "shell", "zsh"} and bash:
                counts["checked"] += 1
                with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False) as handle:
                    handle.write(code)
                    temp_path = handle.name
                try:
                    result = subprocess.run(
                        [bash, "-n", temp_path], capture_output=True, text=True, timeout=20, check=False
                    )
                    if result.returncode != 0:
                        reporter.error(section, f"{rel}: shell example has a syntax error: {result.stderr.strip()[:300]}")
                finally:
                    Path(temp_path).unlink(missing_ok=True)
            elif language == "python":
                counts["checked"] += 1
                try:
                    compile(code, f"{rel}:example", "exec")
                except SyntaxError as exc:
                    reporter.warn(section, f"{rel}: Python example is not a complete module ({exc.msg}, line {exc.lineno})")
            elif language == "go" and gofmt and code.lstrip().startswith("package "):
                counts["checked"] += 1
                with tempfile.NamedTemporaryFile("w", suffix=".go", delete=False) as handle:
                    handle.write(code)
                    temp_path = handle.name
                try:
                    result = subprocess.run(
                        [gofmt, "-e", temp_path], capture_output=True, text=True, timeout=20, check=False
                    )
                    if result.returncode != 0:
                        reporter.error(section, f"{rel}: Go example does not parse: {result.stderr.strip()[:300]}")
                finally:
                    Path(temp_path).unlink(missing_ok=True)
            else:
                counts["skipped"] += 1
    print(
        f"  examples: {counts['blocks']} blocks, {counts['checked']} checked, "
        f"{counts['skipped']} skipped (language or toolchain not checked locally)"
    )


# --------------------------------------------------------------------------
# duplicates
# --------------------------------------------------------------------------

def _shingles(words: list[str], size: int = 4) -> set[int]:
    """Hashed word n-grams: a cheap prefilter for near-duplicate detection."""
    if len(words) < size:
        return {hash(tuple(words))}
    return {hash(tuple(words[i : i + size])) for i in range(len(words) - size + 1)}


def check_duplicates(skills: list[Skill], reporter: Reporter) -> None:
    section = "duplicates"
    normalized = [(skill.rel_path, normalize_body(skill.body)) for skill in skills]
    token_lists = [text.split() for _, text in normalized]
    shingle_sets = [_shingles(tokens) for tokens in token_lists]

    for i in range(len(normalized)):
        for j in range(i + 1, len(normalized)):
            first_path, _ = normalized[i]
            second_path, _ = normalized[j]
            len_i, len_j = len(token_lists[i]), len(token_lists[j])
            if not len_i or not len_j:
                continue
            # Upper bound of SequenceMatcher.ratio(): 2*min/(len_i+len_j).
            if 2 * min(len_i, len_j) / (len_i + len_j) < 0.75:
                continue
            first_shingles, second_shingles = shingle_sets[i], shingle_sets[j]
            union = len(first_shingles | second_shingles)
            if union and len(first_shingles & second_shingles) / union < 0.15:
                continue
            score = similarity(normalized[i][1], normalized[j][1])
            if score >= 0.90:
                reporter.error(section, f"{first_path} and {second_path} are {score:.0%} similar - merge or differentiate them")
            elif score >= 0.75:
                reporter.warn(section, f"{first_path} and {second_path} are {score:.0%} similar - review for duplication")


# --------------------------------------------------------------------------
# quality
# --------------------------------------------------------------------------

UNSAFE_HINTS = [
    (re.compile(r"--privileged\b"), "privileged container flag"),
    (re.compile(r"InsecureSkipVerify\s*:\s*true"), "TLS verification disabled"),
    (re.compile(r"Access-Control-Allow-Origin\s*:\s*\*"), "wildcard CORS origin"),
    (re.compile(r"0\.0\.0\.0/0"), "world-open network range"),
    (re.compile(r"(?i)disable[d]?\s+(auth|authentication|authorization|tls|ssl)"), "disabling a security control"),
]
NEGATION_RE = re.compile(r"(?i)\b(never|avoid|do not|don't|insecure|unsafe|bad|wrong|anti-pattern|instead of|not recommended|no)\b")


def check_quality(skills: list[Skill], reporter: Reporter) -> None:
    section = "quality"
    for skill in skills:
        rel = skill.rel_path
        description = skill.description
        if description and len(description) < 40:
            reporter.warn(section, f"{rel}: description may be too vague for reliable activation ({len(description)} chars)")
        if len(description) > 160:
            reporter.warn(
                section,
                f"{rel}: description is {len(description)} chars; concise descriptions activate more reliably "
                "(Hermes bundled skills use <= 60)",
            )
        line_count = len(skill.body.splitlines())
        if line_count > MAX_SKILL_LINES:
            reporter.warn(section, f"{rel}: SKILL.md is very long ({line_count} lines) - use progressive disclosure")
        files = skill.files()
        if len(files) > 30:
            reporter.warn(section, f"{rel}: {len(files)} files in one skill - consider splitting the domain")
        has_references_dir = any(f.startswith("references/") for f in files)
        if has_references_dir and "references/" not in skill.body:
            reporter.warn(section, f"{rel}: has references/ files but SKILL.md never links to them")

        duplicate_headings = [
            heading for heading in set(re.findall(r"^##\s+(.+)$", skill.body, re.MULTILINE))
            if len(re.findall(rf"^##\s+{re.escape(heading)}$", skill.body, re.MULTILINE)) > 1
        ]
        if duplicate_headings:
            reporter.warn(section, f"{rel}: duplicate h2 headings: {duplicate_headings}")

        in_fence = False
        line_counts: dict[str, int] = {}
        for line in skill.body.splitlines():
            if line.startswith("```"):
                in_fence = not in_fence
                continue
            stripped = line.strip()
            if not in_fence and len(stripped) > 50:
                line_counts[stripped] = line_counts.get(stripped, 0) + 1
        repeated = [line for line, count in line_counts.items() if count > 4]
        if repeated:
            reporter.warn(section, f"{rel}: repeated line {repeated[0][:80]!r} appears more than 4 times")

        for number, line in enumerate(skill.raw.splitlines(), start=1):
            for pattern, label in UNSAFE_HINTS:
                if pattern.search(line) and not NEGATION_RE.search(line):
                    reporter.warn(
                        section,
                        f"{rel}:{number}: mentions {label} without a warning - confirm it is not a recommendation",
                    )


# --------------------------------------------------------------------------
# security
# --------------------------------------------------------------------------

def _repo_text_files() -> list[Path]:
    files: list[Path] = []
    for directory in (SKILLS_DIR, REPO_ROOT / "docs", REPO_ROOT / "scripts", REPO_ROOT / "schemas",
                      REPO_ROOT / "registry", REPO_ROOT / ".github"):
        if not directory.exists():
            continue
        for path in directory.rglob("*"):
            if path.is_file() and path.suffix in {".md", ".py", ".sh", ".json", ".yml", ".yaml", ".go", ".ts"}:
                files.append(path)
    for root_file in ("README.md", "CONTRIBUTING.md", "SECURITY.md", "CHANGELOG.md", "ROADMAP.md"):
        path = REPO_ROOT / root_file
        if path.exists():
            files.append(path)
    return sorted(set(files))


def check_security(skills: list[Skill], reporter: Reporter) -> None:
    section = "security"
    skill_dirs = {skill.directory.resolve() for skill in skills}
    files: set[Path] = set(_repo_text_files())
    for skill in skills:
        for path in skill.directory.rglob("*"):
            if path.is_file() and path.suffix in {".md", ".py", ".sh", ".json", ".yml", ".yaml", ".go", ".ts"}:
                files.add(path)
    scanned = 0
    for path in sorted(files):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        scanned += 1
        rel = rel_posix(path)
        for label, pattern in SECRET_PATTERNS:
            for match in pattern.finditer(text):
                line = text[: match.start()].count("\n") + 1
                reporter.error(section, f"{rel}:{line}: possible secret ({label}) - remove it and rotate the credential")
        if path.suffix == ".md" and any(parent.resolve() in skill_dirs for parent in path.parents):
            for label, pattern in SUSPICIOUS_PATTERNS:
                for match in pattern.finditer(text):
                    line_no = text[: match.start()].count("\n") + 1
                    lines = text.splitlines()
                    context = " ".join(lines[max(0, line_no - 2): line_no])
                    if NEGATION_RE.search(context):
                        reporter.warn(
                            section,
                            f"{rel}:{line_no}: {label} appears in a cautionary example - ensure it is labelled unsafe",
                        )
                    else:
                        reporter.warn(section, f"{rel}:{line_no}: {label} - confirm this is intentional and safe")
    print(f"  security: scanned {scanned} text files")


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

SECTIONS = ["structure", "metadata", "content", "links", "examples", "duplicates", "quality", "security"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate the Halx Engineering Skills repository.")
    parser.add_argument("command", nargs="?", default="all", choices=[*SECTIONS, "all"])
    parser.add_argument("--strict", action="store_true", help="Treat warnings as failures.")
    parser.add_argument("--external", action="store_true", help="With 'links': also check external URLs over the network.")
    parser.add_argument("--skills-root", type=Path, default=SKILLS_DIR, help="Alternative skills root (for tests).")
    args = parser.parse_args(argv)

    skills = discover_skills(args.skills_root)
    reporter = Reporter()
    selected = SECTIONS if args.command == "all" else [args.command]
    resolved_root = args.skills_root.resolve()
    link_base = REPO_ROOT if resolved_root.is_relative_to(REPO_ROOT.resolve()) else resolved_root.parent

    print(f"Validating {len(skills)} skill(s) under {rel_posix(args.skills_root)}")
    for section in selected:
        before_errors, before_warnings = reporter.errors(), reporter.warnings()
        print(f"\n== {section} ==")
        if section == "structure":
            check_structure(skills, reporter, args.skills_root)
        elif section == "metadata":
            check_metadata(skills, reporter)
        elif section == "content":
            check_content(skills, reporter)
        elif section == "links":
            check_links(skills, reporter, external=args.external, base=link_base)
        elif section == "examples":
            check_examples(skills, reporter)
        elif section == "duplicates":
            check_duplicates(skills, reporter)
        elif section == "quality":
            check_quality(skills, reporter)
        elif section == "security":
            check_security(skills, reporter)
        new_errors = reporter.errors() - before_errors
        new_warnings = reporter.warnings() - before_warnings
        reporter.dump_section(section)
        print(f"  {new_errors} error(s), {new_warnings} warning(s)")
    errors, warnings = reporter.errors(), reporter.warnings()
    print(f"\nSummary: {len(skills)} skill(s), {errors} error(s), {warnings} warning(s)")
    if errors or (args.strict and warnings):
        print("FAILED")
        return 1
    print("PASSED" + (" (with warnings)" if warnings else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
