"""The integration gate: every checker reports zero problems against this
repo, and the packaging build produces a reproducible ZIP."""

from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from tests._support import REPO_ROOT, load_check_examples, load_check_skill, load_engine, load_packager

engine = load_engine()
check_skill = load_check_skill()
check_examples = load_check_examples()
packager = load_packager()


class TestRepoGates(unittest.TestCase):
    def test_the_skill_checker_reports_no_problems(self):
        problems = check_skill.check_repo(REPO_ROOT)
        errors = [p for p in problems if p.level == "error"]
        self.assertEqual(
            [check_skill.format_problem(p) for p in errors], [], "check-skill found errors"
        )

    def test_the_example_checker_reports_no_problems(self):
        problems, checked, skipped = check_examples.check_repo(REPO_ROOT)
        errors = [p for p in problems if p.level == "error"]
        self.assertEqual(
            [check_examples.format_problem(p) for p in errors], [], "check-examples found errors"
        )
        self.assertGreater(checked, 0, "no example block was validated")

    def test_the_lint_matrix_is_green(self):
        lines, failures = engine.selftest(REPO_ROOT / "lints" / "fixtures")
        self.assertEqual(failures, [], "the fixture matrix is not green")

    def test_the_lint_gate_script_exits_zero(self):
        import subprocess

        result = subprocess.run(
            ["bash", str(REPO_ROOT / "scripts" / "check-lints.sh")],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("rules fire on failing", result.stdout)

    def test_the_lint_gate_script_reports_a_missing_fixture(self):
        import shutil
        import subprocess
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            shutil.copytree(
                REPO_ROOT,
                root,
                ignore=shutil.ignore_patterns(".git", "dist", "__pycache__", ".codegraph", "graphify-out"),
            )
            shutil.rmtree(root / "lints" / "fixtures" / "cache-headers-correct" / "passing")
            result = subprocess.run(
                ["bash", str(root / "scripts" / "check-lints.sh")],
                capture_output=True,
                text=True,
                cwd=str(root),
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("fixtures missing", result.stderr)


class TestPackaging(unittest.TestCase):
    def test_the_packaging_build_is_reproducible(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = Path(tmp) / "a.zip"
            second = Path(tmp) / "b.zip"
            packager.build(REPO_ROOT, first)
            packager.build(REPO_ROOT, second)
            digest_a = hashlib.sha256(first.read_bytes()).hexdigest()
            digest_b = hashlib.sha256(second.read_bytes()).hexdigest()
            self.assertEqual(digest_a, digest_b)

    def test_the_built_zip_carries_the_expected_entries(self):
        import zipfile

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "pack.zip"
            packager.build(REPO_ROOT, out)
            with zipfile.ZipFile(out) as archive:
                names = set(archive.namelist())
        self.assertIn("plugin.json", names)
        self.assertIn("LICENSE", names)
        self.assertIn("PRIVACY.md", names)
        self.assertIn("assets/icon.png", names)
        self.assertFalse(any("evals" in name for name in names))


class TestPlaybookCopies(unittest.TestCase):
    def test_the_playbook_copies_are_byte_identical(self):
        source = Path("/run/media/rebelius/data/GitHub/facta/ai-coding-playbook")
        if not source.is_dir():
            self.skipTest("the playbook repo is not on this machine")
        copies = sorted((REPO_ROOT / "playbooks").glob("PLAYBOOK_*.md"))
        self.assertTrue(copies, "no playbook copies")
        for copy in copies:
            original = source / copy.name
            self.assertTrue(original.is_file(), "%s has no original" % copy.name)
            self.assertEqual(
                copy.read_bytes(),
                original.read_bytes(),
                "%s drifted from the playbook repo" % copy.name,
            )

    def test_the_devops_frontend_playbook_is_shipped(self):
        self.assertTrue((REPO_ROOT / "playbooks" / "PLAYBOOK_DEVOPS_FRONTEND.md").is_file())
        self.assertTrue((REPO_ROOT / "playbooks" / "PLAYBOOK_FRONTEND.md").is_file())


if __name__ == "__main__":
    unittest.main()
