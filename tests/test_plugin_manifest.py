"""The contract between the manifests and the skills tree."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from tests._support import REPO_ROOT, load_check_skill

checker = load_check_skill()


def _load(rel: str):
    return json.loads((REPO_ROOT / rel).read_text(encoding="utf-8"))


class TestSkillsPairing(unittest.TestCase):
    def test_the_skills_array_matches_the_skills_tree(self):
        plugin = _load(".claude-plugin/plugin.json")
        declared = [Path(entry).name for entry in plugin["skills"]]
        on_disk = sorted(
            d.name for d in (REPO_ROOT / "skills").iterdir() if (d / "SKILL.md").is_file()
        )
        self.assertEqual(sorted(declared), on_disk)

    def test_every_declared_skill_exists_on_disk(self):
        plugin = _load(".claude-plugin/plugin.json")
        for entry in plugin["skills"]:
            self.assertTrue((REPO_ROOT / entry / "SKILL.md").is_file(), "%s is missing" % entry)

    def test_every_skill_on_disk_is_declared(self):
        plugin = _load(".claude-plugin/plugin.json")
        declared = {Path(entry).name for entry in plugin["skills"]}
        on_disk = {
            d.name for d in (REPO_ROOT / "skills").iterdir() if (d / "SKILL.md").is_file()
        }
        self.assertEqual(on_disk - declared, set())


class TestManifestAgreement(unittest.TestCase):
    def test_the_root_and_the_claude_plugin_manifests_agree(self):
        portable = _load("plugin.json")
        claude = _load(".claude-plugin/plugin.json")
        self.assertEqual(portable["name"], claude["name"])
        self.assertEqual(portable["version"], claude["version"])

    def test_the_shipped_manifests_agree(self):
        portable = _load("plugin.json")
        claude = _load(".claude-plugin/plugin.json")
        self.assertEqual(portable["name"], "beautiful-devops-frontend")
        self.assertEqual(portable["version"], claude["version"])
        self.assertEqual(portable["$schema"], checker.PORTABLE_SCHEMA)

    def test_both_marketplaces_name_the_plugin(self):
        name = _load(".claude-plugin/plugin.json")["name"]
        claude_market = _load(".claude-plugin/marketplace.json")
        agents_market = _load(".agents/plugins/marketplace.json")
        self.assertEqual(claude_market["name"], name)
        self.assertEqual(agents_market["name"], name)
        for entry in claude_market["plugins"]:
            self.assertEqual(entry["name"], name)
        for entry in agents_market["plugins"]:
            self.assertEqual(entry["name"], name)

    def test_the_agent_marketplace_has_the_expected_shape(self):
        market = _load(".agents/plugins/marketplace.json")
        entry = market["plugins"][0]
        self.assertEqual(entry["source"], {"source": "local", "path": "./"})
        self.assertEqual(entry["policy"]["installation"], "AVAILABLE")
        self.assertEqual(entry["policy"]["authentication"], "ON_INSTALL")
        self.assertEqual(entry["category"], "Developer Tools")

    def test_the_keywords_are_the_ones_the_series_uses(self):
        portable = _load("plugin.json")
        for keyword in ("frontend", "deployment", "cdn", "csp", "cache", "static-assets"):
            self.assertIn(keyword, portable["keywords"])


if __name__ == "__main__":
    unittest.main()
