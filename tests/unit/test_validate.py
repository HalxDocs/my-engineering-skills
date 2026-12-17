"""Tests for the validator's rules, driven through its CLI (stdlib unittest)."""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from helpers import VALID_BODY, make_skill  # noqa: E402

from validate import main  # noqa: E402


def run(root: Path, *args: str) -> int:
    return main([*args, "--skills-root", str(root)])


class ValidatorTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def run_section(self, *args: str) -> tuple[int, str]:
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = run(self.root, *args)
        return code, buffer.getvalue()

    def test_valid_fixture_passes(self) -> None:
        make_skill(self.root)
        self.assertEqual(self.run_section("all")[0], 0)

    def test_valid_fixture_has_only_section_warnings(self) -> None:
        make_skill(self.root)
        code, output = self.run_section("all", "--strict")
        self.assertEqual(code, 1)
        self.assertIn("recommended section missing", output)
        self.assertIn("0 error(s)", output)

    def test_missing_description_fails(self) -> None:
        directory = make_skill(self.root)
        text = (directory / "SKILL.md").read_text()
        text = text.replace('description: "Exercise the validator end to end with a structurally valid fixture."\n', "")
        (directory / "SKILL.md").write_text(text)
        self.assertEqual(self.run_section("metadata")[0], 1)

    def test_name_must_match_directory(self) -> None:
        directory = make_skill(self.root)
        text = (directory / "SKILL.md").read_text().replace("name: fixture-skill", "name: other-skill")
        (directory / "SKILL.md").write_text(text)
        code, output = self.run_section("metadata")
        self.assertEqual(code, 1)
        self.assertIn("must match directory name", output)

    def test_duplicate_description_fails(self) -> None:
        make_skill(self.root, name="first-skill")
        make_skill(self.root, name="second-skill")
        self.assertEqual(self.run_section("metadata")[0], 1)

    def test_broken_local_link_fails(self) -> None:
        make_skill(self.root, body=VALID_BODY + "\nSee [missing](references/nope.md).\n")
        self.assertEqual(self.run_section("links")[0], 1)

    def test_valid_local_link_passes(self) -> None:
        directory = make_skill(self.root, body=VALID_BODY + "\nSee [guide](references/guide.md).\n")
        (directory / "references").mkdir()
        (directory / "references" / "guide.md").write_text("# Guide\n")
        self.assertEqual(self.run_section("links")[0], 0)

    def test_placeholder_fails(self) -> None:
        make_skill(self.root, body=VALID_BODY + "\nTODO:\n")
        self.assertEqual(self.run_section("content")[0], 1)

    def test_unbalanced_fence_fails(self) -> None:
        make_skill(self.root, body=VALID_BODY + "\n```go\nfunc main() {}\n")
        self.assertEqual(self.run_section("content")[0], 1)

    def test_invalid_json_example_fails(self) -> None:
        make_skill(self.root, body=VALID_BODY + '\n```json\n{"broken": }\n```\n')
        self.assertEqual(self.run_section("examples")[0], 1)

    def test_valid_shell_example_passes(self) -> None:
        make_skill(self.root, body=VALID_BODY + "\n```bash\nset -euo pipefail\necho hello\n```\n")
        self.assertEqual(self.run_section("examples")[0], 0)

    def test_broken_shell_example_fails(self) -> None:
        make_skill(self.root, body=VALID_BODY + "\n```bash\nif [ -f x ]; then\n```\n")
        self.assertEqual(self.run_section("examples")[0], 1)

    def test_near_duplicate_skills_fail(self) -> None:
        make_skill(self.root, name="first-skill", description="First description that is long enough to be valid.")
        make_skill(self.root, name="second-skill", description="Second description that is long enough to be valid.")
        self.assertEqual(self.run_section("duplicates")[0], 1)

    def test_empty_directory_fails_structure(self) -> None:
        make_skill(self.root)
        (self.root / "engineering-foundations" / "empty-group").mkdir()
        self.assertEqual(self.run_section("structure")[0], 1)

    def test_nested_skill_fails_structure(self) -> None:
        directory = make_skill(self.root)
        nested = directory / "child-skill"
        nested.mkdir()
        (nested / "SKILL.md").write_text(
            "---\nname: child-skill\ndescription: Nested skill that should be rejected by structure checks.\n---\n"
        )
        self.assertEqual(self.run_section("structure")[0], 1)

    def test_secret_pattern_fails(self) -> None:
        make_skill(self.root, body=VALID_BODY + "\n```bash\nexport AWS_KEY=AKIAABCDEFGHIJKLMNOP\n```\n")
        self.assertEqual(self.run_section("security")[0], 1)

    def test_halx_category_must_match_path(self) -> None:
        directory = make_skill(self.root)
        text = (directory / "SKILL.md").read_text().replace(
            "category: engineering-foundations", "category: security-engineering"
        )
        (directory / "SKILL.md").write_text(text)
        self.assertEqual(self.run_section("metadata")[0], 1)


if __name__ == "__main__":
    unittest.main()
