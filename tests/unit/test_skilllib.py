"""Unit tests for the shared skill library (stdlib unittest)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from helpers import SCRIPTS  # noqa: E402  (also puts scripts/ on sys.path)

import unittest  # noqa: E402

from skilllib import (  # noqa: E402
    extract_links,
    iter_code_blocks,
    normalize_body,
    parse_frontmatter,
    similarity,
)


class FrontmatterTests(unittest.TestCase):
    def test_valid(self) -> None:
        text = "---\nname: demo\ndescription: A demo skill.\n---\n# Body\n"
        frontmatter, body, error = parse_frontmatter(text)
        self.assertIsNone(error)
        self.assertEqual(frontmatter, {"name": "demo", "description": "A demo skill."})
        self.assertEqual(body.strip(), "# Body")

    def test_missing(self) -> None:
        frontmatter, body, error = parse_frontmatter("# No frontmatter\n")
        self.assertEqual(frontmatter, {})
        self.assertIsNotNone(error)
        self.assertIn("missing", error or "")
        self.assertEqual(body, "# No frontmatter\n")

    def test_unterminated(self) -> None:
        _, _, error = parse_frontmatter("---\nname: demo\n")
        self.assertIsNotNone(error)
        self.assertIn("unterminated", error or "")

    def test_invalid_yaml(self) -> None:
        _, _, error = parse_frontmatter("---\nname: [unclosed\n---\nbody\n")
        self.assertIsNotNone(error)
        self.assertIn("invalid YAML", error or "")

    def test_non_mapping(self) -> None:
        _, _, error = parse_frontmatter("---\n- a\n- b\n---\n")
        self.assertIsNotNone(error)
        self.assertIn("mapping", error or "")


class TextHelpersTests(unittest.TestCase):
    def test_extract_links(self) -> None:
        text = "See [docs](docs/x.md) and ![img](img/a.png) and [web](https://example.com)."
        self.assertEqual(extract_links(text), ["docs/x.md", "img/a.png", "https://example.com"])

    def test_iter_code_blocks(self) -> None:
        text = "intro\n```go\nfmt.Println(1)\n```\n```\nplain\n```\n"
        self.assertEqual(list(iter_code_blocks(text)), [("go", "fmt.Println(1)"), ("", "plain")])

    def test_similarity_identical_and_distinct(self) -> None:
        first = normalize_body("## Workflow\nDo the thing carefully.\n")
        second = normalize_body("## Workflow\nDo the thing carefully.\n")
        third = normalize_body("Completely unrelated material about databases.\n")
        self.assertEqual(similarity(first, second), 1.0)
        self.assertLess(similarity(first, third), 0.5)

    def test_similarity_empty(self) -> None:
        self.assertEqual(similarity("", "text"), 0.0)


if __name__ == "__main__":
    unittest.main()
