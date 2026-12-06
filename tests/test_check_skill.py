"""The manifest and skill checker: frontmatter, links, eval layout, the
portable manifest and the OpenAI interface limits."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tests._support import REPO_ROOT, load_check_skill

checker = load_check_skill()


class TestShippedRepo(unittest.TestCase):
    def test_the_repo_reports_no_errors(self):
        problems = checker.check_repo(REPO_ROOT)
        errors = [p for p in problems if p.level == "error"]
        self.assertEqual(
            [format_checker.format_problem(p) for p in errors], [], "the repo has errors"
        )

    def test_the_three_skills_are_present(self):
        names = sorted(
            d.name for d in (REPO_ROOT / "skills").iterdir() if (d / "SKILL.md").is_file()
        )
        self.assertEqual(
            names,
            [
                "devops-frontend-best-practices",
                "devops-frontend-port",
                "devops-frontend-review",
            ],
        )


class TestDocLinks(unittest.TestCase):
    def _readme(self, body: str) -> Path:
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        root = Path(tmp)
        (root / "README.md").write_text(body, encoding="utf-8")
        return root

    def test_a_broken_relative_link_is_an_error(self):
        root = self._readme("# Demo\n\n[missing](nope.md)\n")
        problems = checker.check_repo(root)
        self.assertTrue(any("broken link nope.md" in p.message for p in problems))

    def test_a_broken_badge_target_is_an_error(self):
        # The outer target of [![alt](img)](target) is a link of its own and
        # must be checked, not only the inner image.
        root = self._readme("# Demo\n\n[![alt](https://example.com/i.svg)](nope.md)\n")
        problems = checker.check_repo(root)
        self.assertTrue(any("broken link nope.md" in p.message for p in problems))

    def test_a_badge_target_that_exists_is_not_an_error(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        root = Path(tmp)
        (root / "LICENSE").write_text("MIT\n", encoding="utf-8")
        (root / "README.md").write_text(
            "# Demo\n\n[![alt](https://example.com/i.svg)](LICENSE)\n", encoding="utf-8"
        )
        problems = checker.check_repo(root)
        self.assertFalse(any("broken link" in p.message for p in problems))


class TestFrontmatter(unittest.TestCase):
    def _skill(self, body: str) -> Path:
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        root = Path(tmp)
        skill = root / "skills" / "demo"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(body, encoding="utf-8")
        (root / "README.md").write_text("# Demo\n", encoding="utf-8")
        return root

    def test_an_unknown_frontmatter_key_is_an_error(self):
        root = self._skill("---\nname: demo\ncolour: blue\n---\n\nBody\n")
        problems = checker.check_repo(root)
        self.assertTrue(any("unknown frontmatter key" in p.message for p in problems))

    def test_the_name_must_equal_the_folder_name(self):
        root = self._skill("---\nname: other\ndescription: A demo.\n---\n\nBody\n")
        problems = checker.check_repo(root)
        self.assertTrue(any("must equal the folder name" in p.message for p in problems))

    def test_the_description_is_required(self):
        root = self._skill("---\nname: demo\n---\n\nBody\n")
        problems = checker.check_repo(root)
        self.assertTrue(any("missing description" in p.message for p in problems))

    def test_an_over_long_description_is_an_error(self):
        root = self._skill("---\nname: demo\ndescription: %s\n---\n\nBody\n" % ("x" * 1100))
        problems = checker.check_repo(root)
        self.assertTrue(any("description exceeds" in p.message for p in problems))

    def test_the_frontmatter_must_parse(self):
        root = self._skill("---\nname: demo\n  bad: indent\n---\n\nBody\n")
        problems = checker.check_repo(root)
        self.assertTrue(problems)


class TestReferences(unittest.TestCase):
    def test_an_orphan_reference_is_an_error(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        root = Path(tmp)
        skill = root / "skills" / "demo"
        (skill / "references").mkdir(parents=True)
        (skill / "SKILL.md").write_text(
            "---\nname: demo\ndescription: A demo.\n---\n\nBody\n", encoding="utf-8"
        )
        (skill / "references" / "orphan.md").write_text("orphan\n", encoding="utf-8")
        problems = checker.check_repo(root)
        self.assertTrue(any("orphan reference" in p.message for p in problems))

    def test_a_linked_reference_is_not_an_orphan(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        root = Path(tmp)
        skill = root / "skills" / "demo"
        (skill / "references").mkdir(parents=True)
        (skill / "SKILL.md").write_text(
            "---\nname: demo\ndescription: A demo.\n---\n\n"
            "See [the digest](references/digest.md).\n",
            encoding="utf-8",
        )
        (skill / "references" / "digest.md").write_text("digest\n", encoding="utf-8")
        problems = checker.check_repo(root)
        self.assertFalse(any("orphan reference" in p.message for p in problems))


class TestEvalLayout(unittest.TestCase):
    def _case(self, case_yaml: str, prompt: str, graders: dict) -> Path:
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        root = Path(tmp)
        case = root / "skills" / "demo" / "evals" / "demo-case"
        (case / "graders").mkdir(parents=True)
        (root / "skills" / "demo").mkdir(parents=True, exist_ok=True)
        (root / "skills" / "demo" / "SKILL.md").write_text(
            "---\nname: demo\ndescription: A demo.\n---\n\nBody\n", encoding="utf-8"
        )
        (root / "README.md").write_text("# Demo\n", encoding="utf-8")
        (root / "CHANGELOG.md").write_text(
            "## [Unreleased]\n\n## [0.1.0] - 2026-12-05\n\n"
            "[Unreleased]: https://example.com/compare/v0.1.0...HEAD\n"
            "[0.1.0]: https://example.com/releases/tag/v0.1.0\n",
            encoding="utf-8",
        )
        (root / ".claude-plugin").mkdir(exist_ok=True)
        (root / ".claude-plugin" / "plugin.json").write_text(
            '{"name": "demo", "version": "0.1.0"}\n', encoding="utf-8"
        )
        (root / ".claude-plugin" / "marketplace.json").write_text(
            '{"name": "demo", "plugins": [{"name": "demo"}]}\n', encoding="utf-8"
        )
        (case / "case.yaml").write_text(case_yaml, encoding="utf-8")
        (case / "prompt.md").write_text(prompt, encoding="utf-8")
        (case / "place-files.sh").write_text(
            "#!/usr/bin/env bash\ncp -R \"$(dirname \"$0\")/files/.\" .\n", encoding="utf-8"
        )
        for name, body in graders.items():
            (case / "graders" / name).write_text(body, encoding="utf-8")
        return root

    GOOD_CASE = (
        'schema_version: "1.1"\nname: demo-case\nexpected_outcome: |\n  It works.\n'
    )
    GOOD_PROMPT = "---\ntags: [demo]\nmax_turns: 30\ntimeout_seconds: 900\n---\n\nDo it.\n"
    GOOD_GRADER = "---\ntype: llm\nfocus: outcome\nweight: 1\n---\n\nIt works.\n"

    def test_a_complete_case_passes(self):
        root = self._case(self.GOOD_CASE, self.GOOD_PROMPT, {"01-ok.md": self.GOOD_GRADER})
        problems = checker.check_repo(root)
        self.assertEqual([p.message for p in problems], [])

    def test_the_case_name_must_equal_the_folder_name(self):
        root = self._case(
            'schema_version: "1.1"\nname: other\nexpected_outcome: |\n  It works.\n',
            self.GOOD_PROMPT,
            {"01-ok.md": self.GOOD_GRADER},
        )
        problems = checker.check_repo(root)
        self.assertTrue(any("must equal the folder name" in p.message for p in problems))

    def test_the_grader_numbers_must_be_contiguous(self):
        root = self._case(
            self.GOOD_CASE,
            self.GOOD_PROMPT,
            {"01-ok.md": self.GOOD_GRADER, "03-ok.md": self.GOOD_GRADER},
        )
        problems = checker.check_repo(root)
        self.assertTrue(any("not contiguous" in p.message for p in problems))

    def test_a_grader_needs_type_focus_and_weight(self):
        root = self._case(
            self.GOOD_CASE, self.GOOD_PROMPT, {"01-ok.md": "---\ntype: llm\n---\n\nBody\n"}
        )
        problems = checker.check_repo(root)
        self.assertTrue(any("missing focus" in p.message for p in problems))

    def test_a_grader_body_must_not_be_empty(self):
        root = self._case(
            self.GOOD_CASE,
            self.GOOD_PROMPT,
            {"01-ok.md": "---\ntype: llm\nfocus: outcome\nweight: 1\n---\n\n"},
        )
        problems = checker.check_repo(root)
        self.assertTrue(any("grader body is empty" in p.message for p in problems))

    def test_the_prompt_needs_tags_max_turns_and_timeout(self):
        root = self._case(
            self.GOOD_CASE, "---\ntags: [demo]\n---\n\nDo it.\n", {"01-ok.md": self.GOOD_GRADER}
        )
        problems = checker.check_repo(root)
        self.assertTrue(any("missing max_turns" in p.message for p in problems))


class TestPortableManifest(unittest.TestCase):
    def test_the_shipped_portable_manifest_is_valid(self):
        data = json.loads((REPO_ROOT / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(data["$schema"], checker.PORTABLE_SCHEMA)
        for key in data:
            self.assertIn(key, checker.PORTABLE_KEYS, "key %r is not in the schema" % key)
        interface = data["extensions"]["com.openai"]["interface"]
        self.assertLessEqual(len(interface["displayName"]), 30)
        self.assertLessEqual(len(interface["shortDescription"]), 30)
        self.assertLessEqual(len(interface["developerName"]), 80)
        self.assertLessEqual(len(interface["category"]), 80)
        self.assertLessEqual(len(interface["longDescription"]), 4000)
        self.assertLessEqual(len(interface["capabilities"]), 20)
        for capability in interface["capabilities"]:
            self.assertLessEqual(len(capability), 120)
        prompts = interface["defaultPrompt"]
        self.assertLessEqual(len(prompts), 3)
        self.assertEqual(len(prompts), len(set(prompts)))
        for prompt in prompts:
            self.assertLessEqual(len(prompt), 128)
        for key in checker.OPENAI_URL_KEYS:
            self.assertTrue(interface[key].startswith("https://"))
        self.assertRegex(interface["brandColor"], checker.HEX_COLOR_RE)

    def test_the_icon_exists_and_is_big_enough(self):
        data = json.loads((REPO_ROOT / "plugin.json").read_text(encoding="utf-8"))
        interface = data["extensions"]["com.openai"]["interface"]
        for key in ("composerIcon", "logo"):
            path = (REPO_ROOT / "plugin.json").parent / interface[key]
            self.assertTrue(path.is_file(), "%s is missing" % interface[key])
            size = checker._png_size(path)
            self.assertIsNotNone(size)
            self.assertGreaterEqual(size[0], 48)
            self.assertEqual(size[0], size[1])


class TestMarketplaceAndChangelog(unittest.TestCase):
    def test_the_marketplace_names_the_plugin(self):
        plugin = json.loads(
            (REPO_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")
        )
        market = json.loads(
            (REPO_ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8")
        )
        self.assertEqual(market["name"], plugin["name"])
        for entry in market["plugins"]:
            self.assertEqual(entry["name"], plugin["name"])

    def test_the_portable_marketplace_names_the_plugin(self):
        plugin = json.loads(
            (REPO_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")
        )
        market = json.loads(
            (REPO_ROOT / ".agents" / "plugins" / "marketplace.json").read_text(encoding="utf-8")
        )
        self.assertEqual(market["name"], plugin["name"])
        for entry in market["plugins"]:
            self.assertEqual(entry["name"], plugin["name"])

    def test_the_changelog_carries_the_version_and_compare_links(self):
        text = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("## [Unreleased]", text)
        self.assertIn("## [0.1.0]", text)
        self.assertIn("[Unreleased]:", text)
        self.assertIn("0.1.0", text)


format_checker = checker


if __name__ == "__main__":
    unittest.main()
