"""The example gate: block discovery, the ledger, and the drift detection."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tests._support import REPO_ROOT, load_check_examples

checker = load_check_examples()


class TestBlockDiscovery(unittest.TestCase):
    def test_blocks_are_found_in_every_language(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "doc.md"
            path.write_text(
                "# Doc\n\n```yaml\na: 1\n```\n\n```json\n{\"a\": 1}\n```\n\n"
                "```bash\necho hi\n```\n",
                encoding="utf-8",
            )
            blocks = checker.find_blocks(Path(tmp), path)
            self.assertEqual(len(blocks), 3)
            self.assertEqual([b.lang for b in blocks], ["yaml", "json", "bash"])
            self.assertEqual([b.index for b in blocks], [1, 2, 3])

    def test_a_block_line_is_the_first_content_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "doc.md"
            path.write_text("```yaml\na: 1\nb: 2\n```\n", encoding="utf-8")
            blocks = checker.find_blocks(Path(tmp), path)
            self.assertEqual(blocks[0].line, 2)
            self.assertEqual(checker.first_code_line(blocks[0].code), "a: 1")

    def test_an_indented_block_is_dedented(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "doc.md"
            path.write_text("```yaml\n  a: 1\n  b: 2\n```\n", encoding="utf-8")
            blocks = checker.find_blocks(Path(tmp), path)
            self.assertEqual(blocks[0].code.strip(), "a: 1\nb: 2")


class TestLedger(unittest.TestCase):
    def test_a_first_line_drift_is_reported(self):
        harness = {
            "files": {
                "doc.md": {"blocks": {"1": {"first_line": "wrong", "skip": "quoted"}}}
            }
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "doc.md"
            path.write_text("```yaml\na: 1\n```\n", encoding="utf-8")
            blocks = checker.find_blocks(Path(tmp), path)
            problems = checker.apply_harness(Path(tmp), blocks, harness)
            self.assertTrue(problems)
            self.assertIn("does not match", problems[0].message)

    def test_a_skip_needs_a_reason(self):
        harness = {"files": {"doc.md": {"blocks": {"1": {"first_line": "a: 1", "skip": ""}}}}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "doc.md"
            path.write_text("```yaml\na: 1\n```\n", encoding="utf-8")
            blocks = checker.find_blocks(Path(tmp), path)
            problems = checker.apply_harness(Path(tmp), blocks, harness)
            self.assertTrue(any("skip needs a reason" in p.message for p in problems))

    def test_a_ledger_entry_for_a_missing_file_is_an_error(self):
        harness = {"files": {"gone.md": {"blocks": {"1": {"first_line": "a", "skip": "x"}}}}}
        with tempfile.TemporaryDirectory() as tmp:
            problems = checker.apply_harness(Path(tmp), [], harness)
            self.assertTrue(any("does not exist" in p.message for p in problems))

    def test_the_shipped_ledger_matches_the_docs(self):
        problems, checked, skipped = checker.check_repo(REPO_ROOT)
        self.assertEqual([p.message for p in problems], [])
        self.assertGreater(checked, 0)
        self.assertGreater(skipped, 0)

    def test_the_shipped_ledger_has_a_reason_for_every_skipped_block(self):
        harness = json.loads((REPO_ROOT / "scripts" / "examples.json").read_text(encoding="utf-8"))
        self.assertTrue(harness.get("defaults"), "the ledger needs default skip reasons")
        for reason in harness["defaults"].values():
            self.assertTrue(reason.strip(), "a default reason must not be empty")


class TestValidation(unittest.TestCase):
    def test_a_compliant_block_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "doc.md"
            path.write_text(
                "```json\n"
                '{"key": "Content-Security-Policy", "value": "default-src \'self\'; '
                'script-src \'self\'; frame-ancestors \'none\'; object-src \'none\'"}\n'
                "```\n",
                encoding="utf-8",
            )
            blocks = checker.find_blocks(Path(tmp), path)
            problems = checker.validate_blocks(Path(tmp), blocks, {})
            self.assertEqual([p.message for p in problems], [])

    def test_a_violation_is_reported_against_the_markdown_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "doc.md"
            path.write_text(
                "intro\n\n```json\n"
                '{"key": "Content-Security-Policy", "value": "default-src \'self\'; '
                'script-src \'self\' \'unsafe-inline\'"}\n'
                "```\n",
                encoding="utf-8",
            )
            blocks = checker.find_blocks(Path(tmp), path)
            problems = checker.validate_blocks(Path(tmp), blocks, {})
            self.assertTrue(problems)
            self.assertEqual(problems[0].line, 4)
            self.assertIn("security-headers-present", problems[0].message)

    def test_an_unparsable_json_block_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "doc.md"
            path.write_text("```json\n{ not json }\n```\n", encoding="utf-8")
            blocks = checker.find_blocks(Path(tmp), path)
            problems = checker.validate_blocks(Path(tmp), blocks, {})
            self.assertTrue(problems)
            self.assertIn("json", problems[0].message)

    def test_a_block_in_another_language_needs_a_recorded_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "doc.md"
            path.write_text("```bash\necho hi\n```\n", encoding="utf-8")
            blocks = checker.find_blocks(Path(tmp), path)
            problems = checker.validate_blocks(Path(tmp), blocks, {})
            self.assertTrue(problems)
            self.assertIn("no skip reason", problems[0].message)

    def test_a_default_reason_skips_the_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "doc.md"
            path.write_text("```bash\necho hi\n```\n", encoding="utf-8")
            blocks = checker.find_blocks(Path(tmp), path)
            problems = checker.validate_blocks(Path(tmp), blocks, {"bash": "a shell command"})
            self.assertEqual([p.message for p in problems], [])


if __name__ == "__main__":
    unittest.main()
