"""Integration tests for the installer against the real skill tree (stdlib unittest)."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
INSTALLER = REPO_ROOT / "scripts" / "install.sh"


def run_installer(dest: Path, *args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", str(INSTALLER), "--target", "portable", "--dest", str(dest), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def skill_count() -> int:
    return len(list((REPO_ROOT / "skills").rglob("SKILL.md")))


@unittest.skipUnless(shutil.which("bash"), "bash is required")
class InstallerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.dest = self.tmp / "skills"

    def test_dry_run_writes_nothing(self) -> None:
        result = run_installer(self.dest, "--dry-run", cwd=self.tmp)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("would-install", result.stdout)
        self.assertFalse(self.dest.exists())

    def test_install_is_idempotent_and_uninstall_removes_only_owned_files(self) -> None:
        first = run_installer(self.dest, cwd=self.tmp)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(len(list(self.dest.rglob("SKILL.md"))), skill_count())
        self.assertTrue((self.dest / ".halx-skills-manifest").exists())

        user_file = self.dest / "user-owned.md"
        user_file.write_text("mine\n")

        second = run_installer(self.dest, cwd=self.tmp)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIn("unchanged", second.stdout)

        removal = run_installer(self.dest, "--uninstall", cwd=self.tmp)
        self.assertEqual(removal.returncode, 0, removal.stderr)
        self.assertEqual(list(self.dest.rglob("SKILL.md")), [])
        self.assertFalse((self.dest / ".halx-skills-manifest").exists())
        self.assertTrue(user_file.exists())

    def test_existing_skill_is_not_overwritten_without_force(self) -> None:
        rel = next(
            path.parent.relative_to(REPO_ROOT / "skills")
            for path in sorted((REPO_ROOT / "skills").rglob("SKILL.md"))
        )
        existing = self.dest / rel
        existing.mkdir(parents=True)
        marker = existing / "SKILL.md"
        marker.write_text("user content\n")

        result = run_installer(self.dest, cwd=self.tmp)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(marker.read_text(), "user content\n")
        self.assertIn("exists and differs", result.stderr)

        forced = run_installer(self.dest, "--force", cwd=self.tmp)
        self.assertEqual(forced.returncode, 0, forced.stderr)
        self.assertNotEqual(marker.read_text(), "user content\n")

    def test_uninstall_without_manifest_fails_cleanly(self) -> None:
        self.dest.mkdir()
        result = run_installer(self.dest, "--uninstall", cwd=self.tmp)
        self.assertEqual(result.returncode, 1)
        self.assertIn("no manifest", result.stderr.lower())

    def test_unknown_skill_lists_available(self) -> None:
        result = run_installer(self.dest, "--skill", "definitely-not-a-skill", cwd=self.tmp)
        self.assertEqual(result.returncode, 1)
        self.assertIn("unknown skill", result.stderr)


if __name__ == "__main__":
    unittest.main()
