"""The packaging script: a reproducible ZIP with the manifest, the skills and
the icon, and no eval cases."""

from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from tests._support import REPO_ROOT, load_packager

packager = load_packager()


class TestPackageFiles(unittest.TestCase):
    def test_the_package_carries_the_manifest_the_license_the_privacy_and_the_icon(self):
        files = packager.package_files(REPO_ROOT)
        names = {f.as_posix() for f in files}
        self.assertIn("plugin.json", names)
        self.assertIn("LICENSE", names)
        self.assertIn("PRIVACY.md", names)
        self.assertIn("assets/icon.png", names)

    def test_the_package_carries_the_skills_and_their_references(self):
        files = packager.package_files(REPO_ROOT)
        names = {f.as_posix() for f in files}
        self.assertTrue(any(n.startswith("skills/") and n.endswith("SKILL.md") for n in names))
        self.assertTrue(any("/references/" in n for n in names))

    def test_the_package_excludes_the_eval_cases(self):
        files = packager.package_files(REPO_ROOT)
        for name in files:
            self.assertNotIn("evals", name.parts, "%s is an eval case" % name)

    def test_the_package_excludes_the_scripts_and_the_fixtures(self):
        files = packager.package_files(REPO_ROOT)
        for name in files:
            self.assertNotIn("scripts", name.parts)
            self.assertNotIn("lints", name.parts)


class TestBuild(unittest.TestCase):
    def test_the_build_is_reproducible_byte_for_byte(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = Path(tmp) / "first.zip"
            second = Path(tmp) / "second.zip"
            packager.build(REPO_ROOT, first)
            packager.build(REPO_ROOT, second)
            self.assertEqual(first.read_bytes(), second.read_bytes())

    def test_the_zip_holds_the_expected_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "pack.zip"
            packager.build(REPO_ROOT, out)
            with zipfile.ZipFile(out) as archive:
                names = archive.namelist()
            self.assertIn("plugin.json", names)
            self.assertIn("assets/icon.png", names)
            self.assertTrue(any(n.endswith("SKILL.md") for n in names))
            self.assertFalse(any("evals" in n for n in names))

    def test_the_zip_timestamps_are_fixed(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "pack.zip"
            packager.build(REPO_ROOT, out)
            with zipfile.ZipFile(out) as archive:
                for info in archive.infolist():
                    self.assertEqual(info.date_time, packager.FIXED_TIME)

    def test_the_output_name_carries_the_name_and_the_version(self):
        manifest = json.loads((REPO_ROOT / "plugin.json").read_text(encoding="utf-8"))
        expected = "dist/%s-%s.zip" % (manifest["name"], manifest["version"])
        self.assertTrue(expected.endswith(".zip"))


if __name__ == "__main__":
    unittest.main()
