"""The policy engine: every rule fires on its failing fixture and stays
silent on its passing one."""

from __future__ import annotations

import unittest
from pathlib import Path

from tests._support import REPO_ROOT, load_engine

engine = load_engine()
FIXTURES = REPO_ROOT / "lints" / "fixtures"


class TestRuleTable(unittest.TestCase):
    def test_every_rule_has_an_id_a_section_and_a_summary(self):
        self.assertGreaterEqual(len(engine.RULES), 9)
        for rule in engine.RULES:
            self.assertTrue(rule.id, "a rule needs an id")
            self.assertRegex(rule.id, r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
            self.assertTrue(rule.section, "%s needs a playbook section" % rule.id)
            self.assertTrue(rule.summary, "%s needs a summary" % rule.id)

    def test_rule_ids_are_unique(self):
        ids = [rule.id for rule in engine.RULES]
        self.assertEqual(len(ids), len(set(ids)))

    def test_the_expected_rules_are_present(self):
        expected = {
            "assets-immutable-hashed",
            "no-secrets-in-dist",
            "config-schema-validated",
            "cache-headers-correct",
            "security-headers-present",
            "version-skew-retained",
            "build-budgets-enforced",
            "artifact-signed-checksummed",
            "rollback-health-gates",
        }
        self.assertEqual({rule.id for rule in engine.RULES}, expected)

    def test_every_rule_cites_the_devops_frontend_playbook(self):
        for rule in engine.RULES:
            self.assertIn("DEVOPS_FRONTEND", rule.section)


class TestFixtureMatrix(unittest.TestCase):
    def test_every_rule_has_both_fixtures(self):
        for rule in engine.RULES:
            for label in ("failing", "passing"):
                directory = FIXTURES / rule.id / label
                self.assertTrue(directory.is_dir(), "missing fixture %s/%s" % (rule.id, label))
                self.assertTrue(
                    any(p.is_file() for p in directory.rglob("*")),
                    "empty fixture %s/%s" % (rule.id, label),
                )

    def test_the_failing_fixture_fires_the_rule(self):
        for rule in engine.RULES:
            findings = engine.scan_path(FIXTURES / rule.id / "failing", rule.id)
            hits = [f for f in findings if f.rule == rule.id]
            self.assertTrue(
                hits,
                "%s did not fire on its failing fixture" % rule.id,
            )

    def test_the_passing_fixture_stays_silent(self):
        for rule in engine.RULES:
            findings = engine.scan_path(FIXTURES / rule.id / "passing", rule.id)
            hits = [f for f in findings if f.rule == rule.id]
            self.assertFalse(
                hits,
                "%s fired on its passing fixture: %s"
                % (rule.id, "; ".join(engine.format_finding(f) for f in hits)),
            )

    def test_a_finding_carries_the_rule_the_path_and_a_line(self):
        findings = engine.scan_path(FIXTURES / "cache-headers-correct" / "failing", "cache-headers-correct")
        hits = [f for f in findings if f.rule == "cache-headers-correct"]
        self.assertTrue(hits)
        for finding in hits:
            self.assertEqual(finding.rule, "cache-headers-correct")
            self.assertTrue(finding.path)
            self.assertGreaterEqual(finding.line, 1)
            self.assertTrue(finding.message)


class TestSelftest(unittest.TestCase):
    def test_the_selftest_matrix_is_green(self):
        lines, failures = engine.selftest(FIXTURES)
        self.assertEqual(failures, [], "the fixture matrix is not green")
        self.assertTrue(lines)
        for rule in engine.RULES:
            self.assertTrue(
                any(rule.id in line and "ok" in line for line in lines),
                "the table has no ok row for %s" % rule.id,
            )

    def test_the_table_names_every_rule_and_both_fixtures(self):
        lines, _ = engine.selftest(FIXTURES)
        body = "\n".join(lines)
        for rule in engine.RULES:
            self.assertIn(rule.id, body)
        self.assertIn("failing", body)
        self.assertIn("passing", body)


class TestScanning(unittest.TestCase):
    def test_a_clean_tree_has_no_finding_for_its_own_rule(self):
        # A fixture tree is a whole deploy, so it may legitimately violate
        # another rule; the per-rule-id filter is what makes the matrix
        # meaningful.
        findings = engine.scan_path(FIXTURES / "rollback-health-gates" / "passing", "scan")
        self.assertEqual([f for f in findings if f.rule == "rollback-health-gates"], [])

    def test_a_multi_document_yaml_input_parses(self):
        text = "a: 1\n---\nb: 2\n"
        self.assertEqual(engine.scan_text(text, "doc.yaml"), [])

    def test_a_jsonc_input_parses(self):
        engine.parse_jsonc('{ // a comment\n  "a": 1 /* another */\n}')
        with self.assertRaises(ValueError):
            engine.parse_jsonc("{ not json }")

    def test_a_text_config_input_is_read(self):
        text = "/assets/*\n  Cache-Control: public, max-age=31536000, immutable\n"
        blocks = engine.parse_headers_file(text, "_headers")
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0].pattern, "/assets/*")
        self.assertEqual(blocks[0].headers["cache-control"], "public, max-age=31536000, immutable")

    def test_the_engine_exits_non_zero_with_findings(self):
        directory = FIXTURES / "no-secrets-in-dist" / "failing"
        self.assertTrue(engine.scan_path(directory, "scan"))

    def test_the_engine_exits_zero_when_clean(self):
        directory = FIXTURES / "no-secrets-in-dist" / "passing"
        findings = [
            f
            for f in engine.scan_path(directory, "scan")
            if f.rule == "no-secrets-in-dist"
        ]
        self.assertEqual(findings, [])


class TestHostShapes(unittest.TestCase):
    """The header rules read the `_headers`, `nginx.conf` and `firebase.json`
    shapes alike, so a host swap does not silently drop the headers."""

    def _scan(self, name: str, text: str, rule: str):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / name).write_text(text, encoding="utf-8")
            findings = [
                f
                for f in engine.scan_path(root, "scan")
                if f.rule == rule
            ]
            return [engine.format_finding(f) for f in findings]

    CANONICAL_HEADERS = """Strict-Transport-Security: max-age=31536000; includeSubDomains
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(), geolocation=()
Content-Security-Policy: default-src 'self'; frame-ancestors 'none'; object-src 'none'
"""

    def test_the_canonical_headers_shape_is_clean(self):
        text = (
            "/assets/*\n  Cache-Control: public, max-age=31536000, immutable\n"
            "/index.html\n  Cache-Control: no-cache\n"
            "/config.json\n  Cache-Control: no-cache\n"
            "/version.json\n  Cache-Control: no-cache\n"
            "/*\n  " + self.CANONICAL_HEADERS.replace("\n", "\n  ")
            + "/admin/*\n  X-Robots-Tag: noindex, nofollow\n"
        )
        self.assertEqual(self._scan("_headers", text, "cache-headers-correct"), [])
        self.assertEqual(self._scan("_headers", text, "security-headers-present"), [])

    def test_a_specific_path_inherits_the_catch_all_block(self):
        # The `/*` block carries the security headers; a path block must not
        # drop them, or the rule would fire on a correct configuration.
        text = (
            "/index.html\n  Cache-Control: no-cache\n"
            "/*\n  " + self.CANONICAL_HEADERS.replace("\n", "\n  ")
            + "/admin/*\n  X-Robots-Tag: noindex, nofollow\n"
        )
        self.assertEqual(self._scan("_headers", text, "security-headers-present"), [])

    def test_the_nginx_shape_is_clean(self):
        text = (
            "server {\n"
            "  add_header Strict-Transport-Security \"max-age=31536000; includeSubDomains\" always;\n"
            "  add_header X-Content-Type-Options nosniff always;\n"
            "  add_header Referrer-Policy \"strict-origin-when-cross-origin\" always;\n"
            "  add_header Permissions-Policy \"camera=(), microphone=(), geolocation=()\" always;\n"
            "  add_header Content-Security-Policy \"default-src 'self'; frame-ancestors 'none'; object-src 'none'\" always;\n"
            "  location /assets/ { expires 1y; add_header Cache-Control \"public, immutable\"; }\n"
            "  location = /index.html { add_header Cache-Control \"no-cache\"; }\n"
            "  location = /config.json { add_header Cache-Control \"no-cache\"; }\n"
            "  location = /version.json { add_header Cache-Control \"no-cache\"; }\n"
            "  location /admin/ { add_header X-Robots-Tag \"noindex, nofollow\"; }\n"
            "}\n"
        )
        self.assertEqual(self._scan("nginx.conf", text, "cache-headers-correct"), [])
        self.assertEqual(self._scan("nginx.conf", text, "security-headers-present"), [])

    def test_an_nginx_location_without_a_cache_header_is_reported(self):
        text = (
            "server {\n"
            "  add_header X-Content-Type-Options nosniff always;\n"
            "  location /assets/ { expires 1y; }\n"
            "}\n"
        )
        findings = self._scan("nginx.conf", text, "cache-headers-correct")
        self.assertTrue(findings, "the assets location carries no Cache-Control")

    def test_the_firebase_shape_is_clean(self):
        text = """{
  "hosting": {
    "headers": [
      { "source": "**", "headers": [
          { "key": "Strict-Transport-Security", "value": "max-age=31536000; includeSubDomains" },
          { "key": "X-Content-Type-Options", "value": "nosniff" },
          { "key": "Referrer-Policy", "value": "strict-origin-when-cross-origin" },
          { "key": "Permissions-Policy", "value": "camera=(), microphone=(), geolocation=()" },
          { "key": "Content-Security-Policy", "value": "default-src 'self'; frame-ancestors 'none'; object-src 'none'" }
      ] },
      { "source": "/assets/**", "headers": [
          { "key": "Cache-Control", "value": "public, max-age=31536000, immutable" } ] },
      { "source": "/index.html", "headers": [ { "key": "Cache-Control", "value": "no-cache" } ] },
      { "source": "/config.json", "headers": [ { "key": "Cache-Control", "value": "no-cache" } ] },
      { "source": "/version.json", "headers": [ { "key": "Cache-Control", "value": "no-cache" } ] },
      { "source": "/admin/**", "headers": [ { "key": "X-Robots-Tag", "value": "noindex, nofollow" } ] }
    ]
  }
}"""
        self.assertEqual(self._scan("firebase.json", text, "cache-headers-correct"), [])
        self.assertEqual(self._scan("firebase.json", text, "security-headers-present"), [])

    def test_a_quoted_header_value_keeps_its_inner_semicolon(self):
        blocks = engine.parse_nginx(
            'add_header Content-Security-Policy "default-src \'self\'; object-src \'none\'" always;\n',
            "nginx.conf",
        )
        self.assertEqual(
            blocks[0].headers["content-security-policy"],
            "default-src 'self'; object-src 'none'",
        )


class TestScanText(unittest.TestCase):
    def test_a_secret_in_a_block_is_reported(self):
        findings = engine.scan_text('const key = "sk_live_abcdefgh12345";', "block.js")
        self.assertTrue(any(f.rule == "no-secrets-in-dist" for f in findings))

    def test_a_public_identifier_is_not_reported(self):
        findings = engine.scan_text(
            'export const dsn = "https://abc123@o456.ingest.sentry.io/789";', "block.js"
        )
        self.assertEqual(findings, [])

    def test_a_weak_csp_in_a_block_is_reported(self):
        text = '{"key": "Content-Security-Policy", "value": "default-src \'self\'; script-src \'self\' \'unsafe-inline\'"}'
        findings = engine.scan_text(text, "block.json")
        self.assertTrue(any(f.rule == "security-headers-present" for f in findings))

    def test_a_strict_csp_in_a_block_is_not_reported(self):
        text = (
            '{"key": "Content-Security-Policy", "value": "default-src \'self\'; '
            'script-src \'self\'; frame-ancestors \'none\'; object-src \'none\'"}'
        )
        findings = engine.scan_text(text, "block.json")
        self.assertEqual(findings, [])


if __name__ == "__main__":
    unittest.main()
