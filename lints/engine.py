#!/usr/bin/env python3
"""The beautiful-devops-frontend policy engine: a stdlib-only scanner for a
web deploy tree (PLAYBOOK_DEVOPS_FRONTEND.md).

Each rule restates one machine-checkable playbook requirement, carries the
section it comes from, and is exercised by fixtures under lints/fixtures/<rule>/:

    lints/fixtures/<rule>/failing   must fire the rule (a finding with its id)
    lints/fixtures/<rule>/passing   must stay silent for the rule

`python3 lints/engine.py --selftest` runs that matrix and prints the
rule-by-rule table; it exits non-zero when a rule stops firing or fires on a
passing fixture. The same scanner backs scripts/check-examples.py, which
validates the JSON, JSONC and YAML example blocks in the docs.

The engine reads the surfaces a frontend deploy actually has:

    dist/                  the build output (bundle, entrypoint, runtime config)
    dist/assets/           content-hashed assets
    _headers               Cloudflare/Netlify header rules (text)
    nginx.conf             self-hosted header rules (text)
    firebase.json          Firebase Hosting header rules (JSON)
    wrangler.jsonc         Cloudflare Workers static assets (JSONC)
    config.schema.json     the runtime config schema
    src/boot.ts            the runtime config loader
    budgets.json           bundle and Web Vitals budgets
    deploy.yaml            release layout, retention and purge policy
    checksums.sha256       the artifact checksum manifest
    sbom.cdx.json          the SBOM
    .github/workflows/     the CI deploy pipeline
    ROLLBACK.md            the rollback runbook

Every rule maps 1:1 to a playbook section and is designed to port to a
host-side checker (a CloudFront/WAF policy, an IaC scanner, or a CI step).
The Python harness is the gate that proves the rules fire.

Stdlib only, Python 3.9+.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

ENGINE_DIR = Path(__file__).resolve().parent
REPO_ROOT = ENGINE_DIR.parent


# --------------------------------------------------------------------------
# YAML subset parser (borrowed from scripts/check-skill.py, loaded by path)
# --------------------------------------------------------------------------


def _load_check_skill():
    """Import scripts/check-skill.py by path to reuse its YAML subset parser."""
    if _load_check_skill.module is not None:
        return _load_check_skill.module
    script = REPO_ROOT / "scripts" / "check-skill.py"
    spec = importlib.util.spec_from_file_location("check_skill", script)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load %s" % script)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    _load_check_skill.module = module
    return module


_load_check_skill.module = None

_ENTRY_RE = re.compile(r"^([^:{}\s\"'][^:]*?)\s*:(\s|$)")


def parse_yaml(text: str) -> Tuple[Any, Dict[Tuple[str, ...], int]]:
    """Parse one YAML document, tolerating inline map sequence entries.

    A CI workflow writes its steps as `- name: build` items with deeper
    sibling keys; the subset parser reads those items as bare scalars, so the
    engine parses with a subclass whose sequence branch treats such an item as
    the first entry of a map and consumes the deeper sibling keys with it.
    """
    module = _load_check_skill()
    return _parser_class(module)(text).parse()


def _parser_class(module):
    YamlParser = module.YamlParser

    class Patched(YamlParser):
        def _parse_seq(self, indent, path):
            items: List[Any] = []
            index = 0
            while True:
                self._skip_empty()
                if self.i >= len(self.lines):
                    break
                line = self.lines[self.i]
                ind = self._indent(line)
                if ind < indent:
                    break
                if ind != indent:
                    raise module.YamlError(self.i + 1, "unexpected indent")
                content = line[ind:]
                if not (content.startswith("- ") or content == "-"):
                    break
                line_no = self.i + 1
                self.i += 1
                item_path = path + (str(index),)
                self.locs[item_path] = line_no
                rest = "" if content == "-" else content[2:].strip()
                if rest == "":
                    self._skip_empty()
                    if self.i < len(self.lines) and self._indent(self.lines[self.i]) > indent:
                        items.append(self._parse_value(self._indent(self.lines[self.i]), item_path))
                    else:
                        items.append(None)
                elif _ENTRY_RE.match(rest):
                    items.append(_parse_inline_map_item(self, rest, indent, item_path))
                else:
                    items.append(self._parse_scalar(rest, line_no))
                index += 1
            return items

    return Patched


def _parse_inline_map_item(parser, rest, seq_indent, path):
    """One sequence item `- key: value` plus its deeper sibling keys."""
    line_no = parser.i
    key, tail = parser._split_key(rest, line_no)
    result: Dict[str, Any] = {}
    parser.locs[path + (key,)] = line_no
    tail = tail.strip()

    def deeper_keys():
        parser._skip_empty()
        if parser.i < len(parser.lines) and not parser._is_empty(parser.lines[parser.i]):
            indent = parser._indent(parser.lines[parser.i])
            if indent > seq_indent:
                result.update(parser._parse_map(indent, path))
                return True
        return False

    if tail in ("|", "|-", "|+", ">", ">-", ">+"):
        result[key] = parser._parse_block(seq_indent, tail)
    elif tail:
        result[key] = parser._parse_scalar(tail, line_no)
        deeper_keys()
    else:
        parser._skip_empty()
        if (
            parser.i < len(parser.lines)
            and not parser._is_empty(parser.lines[parser.i])
            and parser._indent(parser.lines[parser.i]) > seq_indent
        ):
            result[key] = parser._parse_value(parser._indent(parser.lines[parser.i]), path + (key,))
            deeper_keys()
        else:
            result[key] = None
    return result


# --------------------------------------------------------------------------
# JSON / JSONC
# --------------------------------------------------------------------------


def strip_jsonc(text: str) -> str:
    """Remove // and /* */ comments from a JSONC document."""
    out: List[str] = []
    i = 0
    in_string = False
    escaped = False
    while i < len(text):
        ch = text[i]
        if in_string:
            out.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            i += 1
            continue
        if ch == '"':
            in_string = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < len(text) and text[i + 1] == "/":
            while i < len(text) and text[i] != "\n":
                i += 1
            continue
        if ch == "/" and i + 1 < len(text) and text[i + 1] == "*":
            i += 2
            while i + 1 < len(text) and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def parse_jsonc(text: str) -> Any:
    """Parse JSON that may carry comments (wrangler.jsonc) or be plain JSON."""
    return json.loads(strip_jsonc(text))


# --------------------------------------------------------------------------
# Findings and rules
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Finding:
    rule: str          # the rule id this finding belongs to
    message: str       # what failed
    path: str          # the file the finding came from
    line: int          # 1-based line, 1 when not tied to a line


@dataclass
class Rule:
    """One playbook requirement the engine enforces."""

    id: str                      # stable rule id, e.g. "cache-headers-correct"
    section: str                 # the playbook section it restates
    summary: str                 # one line for the rule table


RULES = [
    Rule(
        id="assets-immutable-hashed",
        section="DEVOPS_FRONTEND §3.1/§3.2/§5.1",
        summary="assets under dist/assets/ carry a content hash in their name and the entrypoint references them",
    ),
    Rule(
        id="no-secrets-in-dist",
        section="DEVOPS_FRONTEND §3.2/§6",
        summary="no secrets in the bundle: no private keys, live keys or secret-shaped config fields",
    ),
    Rule(
        id="config-schema-validated",
        section="DEVOPS_FRONTEND §3.2/App. G",
        summary="the runtime config.json is schema-validated and parsed strictly at boot",
    ),
    Rule(
        id="cache-headers-correct",
        section="DEVOPS_FRONTEND §5.1/App. B",
        summary="hashed assets are cached immutable for a year; the entrypoints are revalidated",
    ),
    Rule(
        id="security-headers-present",
        section="DEVOPS_FRONTEND §6/App. B",
        summary="HSTS, nosniff, Referrer-Policy, Permissions-Policy and a strict CSP are set at the edge",
    ),
    Rule(
        id="version-skew-retained",
        section="DEVOPS_FRONTEND §5.2/§5.3",
        summary="previous releases are retained, purges touch the entrypoints only, and version.json carries minApi",
    ),
    Rule(
        id="build-budgets-enforced",
        section="DEVOPS_FRONTEND §3.2/§10",
        summary="bundle and Web Vitals budgets are declared and enforced as a failing CI step",
    ),
    Rule(
        id="artifact-signed-checksummed",
        section="DEVOPS_FRONTEND §3.2/§14",
        summary="the artifact is checksummed, has an SBOM, and is signed and verified before publishing",
    ),
    Rule(
        id="rollback-health-gates",
        section="DEVOPS_FRONTEND §8.1/§8.3/App. H",
        summary="the release smokes the version URL, rolls out behind health gates, and can be rolled back",
    ),
]

RULE_BY_ID: Dict[str, Rule] = {rule.id: rule for rule in RULES}


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------


def find_line(text: str, needle: str, default: int = 1) -> int:
    """The 1-based line of the first occurrence of needle."""
    index = text.find(needle)
    if index < 0:
        return default
    return text[:index].count("\n") + 1


def as_dict(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


def dig(value: Any, *path: str) -> Any:
    for key in path:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def number(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


# --------------------------------------------------------------------------
# File roles
# --------------------------------------------------------------------------


@dataclass
class ScannedFile:
    rel: str
    path: Path
    text: str
    role: str


def classify(rel: str) -> str:
    """The role a file plays in a web deploy, decided from its path."""
    name = rel.rsplit("/", 1)[-1]
    if name == "_headers":
        return "headers"
    if name == "nginx.conf":
        return "nginx"
    if name == "firebase.json":
        return "firebase"
    if name == "wrangler.jsonc":
        return "wrangler"
    if name == "config.schema.json":
        return "schema"
    if name == "config.json":
        return "config"
    if name == "version.json":
        return "version"
    if name == "budgets.json":
        return "budgets"
    if name == "checksums.sha256":
        return "checksums"
    if name == "sbom.cdx.json":
        return "sbom"
    if name == "ROLLBACK.md":
        return "rollback"
    if name == "deploy.yaml":
        return "deploy"
    if name == "boot.ts":
        return "boot"
    if "/.github/workflows/" in "/" + rel and name.endswith((".yml", ".yaml")):
        return "workflow"
    if "/dist/assets/" in "/" + rel:
        return "asset"
    if "/dist/" in "/" + rel:
        return "bundle"
    return "other"


@dataclass
class Tree:
    """The scanned files, grouped by role."""

    files: List[ScannedFile] = field(default_factory=list)

    def by_role(self, role: str) -> List[ScannedFile]:
        return [f for f in self.files if f.role == role]

    def first(self, role: str) -> Optional[ScannedFile]:
        for f in self.files:
            if f.role == role:
                return f
        return None

    def workflows(self) -> List[ScannedFile]:
        return self.by_role("workflow")

    def bundles(self) -> List[ScannedFile]:
        return [f for f in self.files if f.role in ("bundle", "asset")]

    def dist_files(self) -> List[ScannedFile]:
        return [f for f in self.files if f.role in ("bundle", "asset")]


# --------------------------------------------------------------------------
# Header rules (the _headers / nginx / firebase shapes)
# --------------------------------------------------------------------------

ENTRYPOINTS = ("/index.html", "/config.json", "/version.json")


@dataclass
class HeaderBlock:
    pattern: str
    headers: Dict[str, str] = field(default_factory=dict)
    lines: Dict[str, int] = field(default_factory=dict)
    source: str = ""
    kind: str = "glob"        # glob (_headers, firebase) | prefix | exact | all (nginx)
    expires: Optional[int] = None   # the `expires` directive, in seconds


def parse_headers_file(text: str, source: str) -> List[HeaderBlock]:
    """Parse a Cloudflare/Netlify `_headers` file."""
    blocks: List[HeaderBlock] = []
    current: Optional[HeaderBlock] = None
    for number, raw in enumerate(text.splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if not raw[0].isspace():
            current = HeaderBlock(pattern=raw.strip(), kind="glob", source=source)
            blocks.append(current)
            continue
        if current is None:
            continue
        if ":" not in raw:
            continue
        name, _, value = raw.strip().partition(":")
        key = name.strip().lower()
        current.headers[key] = value.strip()
        current.lines[key] = number
    return blocks


def parse_nginx(text: str, source: str) -> List[HeaderBlock]:
    """Parse `add_header` / `expires` directives out of an nginx config.

    A location block is the path: `location /assets/` covers the assets
    directory and `location = /index.html` covers that one file. The
    directives outside any location are the server level, which every path
    inherits.
    """
    blocks: List[HeaderBlock] = []
    server = HeaderBlock(pattern="*", kind="all", source=source)
    blocks.append(server)
    stack: List[HeaderBlock] = []
    current = server
    for directive, terminator, number in _nginx_tokens(text):
        words = _split_words(directive)
        if not words:
            if terminator == "}":
                current = stack.pop() if stack else server
            continue
        if terminator == "{":
            if words[0] == "location":
                kind, pattern = _nginx_location(words)
                if kind is None:            # a regex location: not a path shape
                    # Its headers cannot be attributed to a path, so they
                    # stay in a block that matches nothing.
                    block = HeaderBlock(pattern="", kind="none", source=source)
                    blocks.append(block)
                    stack.append(current)
                    current = block
                    continue
                block = HeaderBlock(pattern=pattern, kind=kind, source=source)
                blocks.append(block)
                stack.append(current)
                current = block
            else:
                stack.append(current)
            continue
        if terminator == "}":
            current = stack.pop() if stack else server
            continue
        if words[0] == "add_header" and len(words) >= 2:
            value = words[2:]
            if len(value) >= 2 and value[-1] == "always":
                value = value[:-1]
            current.headers[words[1].lower()] = " ".join(value)
            current.lines[words[1].lower()] = number
            continue
        if words[0] == "expires" and len(words) >= 2:
            seconds = {"1y": 31536000, "30d": 2592000, "7d": 604800, "1d": 86400, "max": 315360000}.get(words[1])
            if seconds:
                current.expires = seconds
    return blocks


def _nginx_tokens(text: str) -> List[Tuple[str, str, int]]:
    """Split an nginx config into (directive, terminator, line) triples.

    nginx ends a directive with `;`, opens a block with `{` and closes one
    with `}`. A quoted value may hold a `;`, and `#` starts a comment.
    """
    tokens: List[Tuple[str, str, int]] = []
    buf: List[str] = []
    line = 1
    started = 0
    quote = ""
    index = 0
    while index < len(text):
        char = text[index]
        if quote:
            buf.append(char)
            if char == "\\" and index + 1 < len(text):
                buf.append(text[index + 1])
                index += 2
                continue
            if char == quote:
                quote = ""
            if char == "\n":
                line += 1
            index += 1
            continue
        if char in "\"'":
            quote = char
            buf.append(char)
            index += 1
            continue
        if char == "#":
            while index < len(text) and text[index] != "\n":
                index += 1
            continue
        if char == "\n":
            line += 1
            buf.append(char)
            index += 1
            continue
        if char in ";{}":
            directive = "".join(buf)
            buf = []
            tokens.append((directive, char, started or line))
            started = 0
            index += 1
            continue
        if not started and not char.isspace():
            started = line
        buf.append(char)
        index += 1
    return tokens


def _nginx_location(words: List[str]) -> Tuple[Optional[str], str]:
    """The (kind, path) of a `location` directive, or (None, "") for a regex."""
    if len(words) < 2:
        return None, ""
    modifier = words[1]
    if modifier == "=":
        return "exact", " ".join(words[2:])
    if modifier in ("~", "~*"):
        return None, ""
    return "prefix", " ".join(words[1:])


def _split_words(text: str) -> List[str]:
    """Split on whitespace, keeping a quoted value whole.

    A quoted value keeps its inner spaces: nginx writes
    `add_header Strict-Transport-Security "max-age=31536000; includeSubDomains"`,
    and the `;` and the space inside the quotes are part of the value.
    """
    words: List[str] = []
    buf: List[str] = []
    quoted = False
    quote = ""
    for char in text:
        if quoted:
            if char == quote:
                quoted = False
            else:
                buf.append(char)
            continue
        if char in "\"'":
            quoted = True
            quote = char
            continue
        if char.isspace():
            if buf:
                words.append("".join(buf))
                buf = []
            continue
        buf.append(char)
    if buf:
        words.append("".join(buf))
    return words


def parse_firebase_headers(text: str, source: str) -> List[HeaderBlock]:
    """Parse the `hosting.headers` array of a firebase.json."""
    try:
        data = parse_jsonc(text)
    except ValueError:
        return []
    blocks: List[HeaderBlock] = []
    hosting = dig(data, "hosting")
    for entry in as_dict(hosting).get("headers") or []:
        if not isinstance(entry, dict):
            continue
        block = HeaderBlock(pattern=str(entry.get("source", "")), kind="glob", source=source)
        for header in entry.get("headers") or []:
            if not isinstance(header, dict):
                continue
            key = str(header.get("key", "")).lower()
            block.headers[key] = str(header.get("value", ""))
            block.lines[key] = find_line(text, str(header.get("key", "")))
        blocks.append(block)
    return blocks


def header_blocks(tree: Tree) -> List[HeaderBlock]:
    blocks: List[HeaderBlock] = []
    for scanned in tree.files:
        if scanned.role == "headers":
            blocks.extend(parse_headers_file(scanned.text, scanned.rel))
        elif scanned.role == "nginx":
            blocks.extend(parse_nginx(scanned.text, scanned.rel))
        elif scanned.role == "firebase":
            blocks.extend(parse_firebase_headers(scanned.text, scanned.rel))
    return blocks


def matching_block(blocks: Sequence[HeaderBlock], path: str) -> Optional[HeaderBlock]:
    """The header block that covers a path.

    Every host merges the blocks that match: a `_headers` file applies the
    `/*` block to every path and overrides a header with a more specific
    one, an nginx location inherits the server level, and a Firebase source
    pattern applies to the paths it matches. The merged block is what the
    host would actually send, so the rules judge the merged headers.
    """
    matched = [b for b in blocks if _block_matches(b, path)]
    if not matched:
        return None
    merged = HeaderBlock(pattern=path, headers={}, lines={}, source=matched[-1].source)
    expires: Optional[int] = None
    for block in sorted(matched, key=_block_specificity):
        merged.headers.update(block.headers)
        merged.lines.update(block.lines)
        merged.source = block.source
        if block.expires is not None:
            expires = block.expires
    # `expires 1y` sets the max-age of a response; nginx sends it beside the
    # Cache-Control the location sets, so the year survives the merge.
    value = merged.headers.get("cache-control", "")
    if expires is not None and "max-age=" not in value:
        value = "%s, max-age=%d" % (value, expires) if value else "max-age=%d" % expires
        merged.headers["cache-control"] = value
    return merged


def _block_matches(block: HeaderBlock, path: str) -> bool:
    if block.kind == "all":
        return True
    if block.kind == "none":
        return False
    if block.kind == "exact":
        return path == block.pattern
    if block.kind == "prefix":
        return path.startswith(block.pattern)
    return _glob_matches(block.pattern or "/*", path)


def _block_specificity(block: HeaderBlock) -> Tuple[int, int]:
    """How specific a block is: a more specific block overrides a header."""
    if block.kind == "exact":
        return (2, len(block.pattern))
    if block.kind == "prefix":
        return (1, len(block.pattern))
    if block.kind == "glob":
        return (0, len(block.pattern))
    if block.kind == "none":
        return (-2, 0)
    return (-1, 0)


def _glob_matches(pattern: str, path: str) -> bool:
    if pattern in ("*", "**"):
        return True
    regex = "^" + re.escape(pattern).replace(r"\*", ".*") + "$"
    return re.match(regex, path) is not None


def cache_control(block: Optional[HeaderBlock]) -> str:
    if block is None:
        return ""
    return block.headers.get("cache-control", "")


def max_age(value: str) -> Optional[int]:
    match = re.search(r"max-age=(\d+)", value)
    if match:
        return int(match.group(1))
    return None


# --------------------------------------------------------------------------
# Secret shapes
# --------------------------------------------------------------------------

SECRET_PATTERNS = (
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "a private key"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "an AWS access key id"),
    (re.compile(r"\bsk_live_[A-Za-z0-9]{8,}"), "a live Stripe key"),
    (re.compile(r"\bghp_[A-Za-z0-9]{20,}"), "a GitHub token"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"), "a GitHub token"),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}"), "a Slack token"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{30,}"), "a Google API key"),
)

SECRET_KEY_NAMES = {
    "secret",
    "secrets",
    "token",
    "tokens",
    "password",
    "passwd",
    "api_key",
    "apikey",
    "access_key",
    "accesskey",
    "private_key",
    "privatekey",
    "client_secret",
    "refresh_token",
    "bearer_token",
    "authorization",
}


def normalized_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_")


def secret_fields(value: Any) -> List[Tuple[str, str]]:
    """(key, value) pairs whose key name is secret-shaped."""
    found: List[Tuple[str, str]] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for key, item in node.items():
                if normalized_key(key) in SECRET_KEY_NAMES and isinstance(item, (str, int, float)):
                    text = str(item)
                    if text.strip():
                        found.append((str(key), text))
                walk(item)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(value)
    return found


# --------------------------------------------------------------------------
# Rule implementations
# --------------------------------------------------------------------------


def rule_assets_immutable_hashed(tree: Tree) -> List[Finding]:
    """§3.1/§3.2/§5.1: content-hashed asset names, and the entrypoint uses them."""
    findings: List[Finding] = []
    hashed = re.compile(r"\.[0-9a-f]{8,32}\.[A-Za-z0-9]+$")
    for asset in tree.by_role("asset"):
        if not hashed.search(asset.rel):
            findings.append(
                Finding(
                    "assets-immutable-hashed",
                    "asset %s has no content hash in its name; a new build must produce a new name"
                    % asset.rel,
                    asset.rel,
                    1,
                )
            )
    entry = tree.first("bundle")
    index_html = next((f for f in tree.files if f.rel.endswith("dist/index.html")), None)
    if index_html is not None:
        for reference in re.findall(r"[\"'](/assets/[^\"']+)[\"']", index_html.text):
            name = reference.rsplit("/", 1)[-1]
            if not hashed.search(name):
                findings.append(
                    Finding(
                        "assets-immutable-hashed",
                        "the entrypoint references %s, which carries no content hash" % reference,
                        index_html.rel,
                        find_line(index_html.text, reference),
                    )
                )
    return findings


def rule_no_secrets_in_dist(tree: Tree) -> List[Finding]:
    """§3.2/§6: nothing secret ships in the bundle."""
    findings: List[Finding] = []
    for scanned in tree.bundles():
        for pattern, what in SECRET_PATTERNS:
            match = pattern.search(scanned.text)
            if match:
                findings.append(
                    Finding(
                        "no-secrets-in-dist",
                        "the bundle embeds %s; only public identifiers may ship" % what,
                        scanned.rel,
                        find_line(scanned.text, match.group(0)),
                    )
                )
        if scanned.rel.endswith(".json"):
            try:
                data = parse_jsonc(scanned.text)
            except ValueError:
                data = None
            for key, value in secret_fields(data):
                findings.append(
                    Finding(
                        "no-secrets-in-dist",
                        "config field %r holds a secret-shaped value; move it to the API" % key,
                        scanned.rel,
                        find_line(scanned.text, key),
                    )
                )
    return findings


def rule_config_schema_validated(tree: Tree) -> List[Finding]:
    """§3.2/App. G: the runtime config is schema-validated and parsed strictly."""
    findings: List[Finding] = []
    config = tree.first("config")
    if config is None:
        findings.append(
            Finding(
                "config-schema-validated",
                "no runtime config.json in the tree; a build-once deploy configures at runtime",
                "config.json",
                1,
            )
        )
    else:
        try:
            data = parse_jsonc(config.text)
        except ValueError:
            data = None
        for key in ("apiBaseUrl",):
            if dig(data, key) in (None, ""):
                findings.append(
                    Finding(
                        "config-schema-validated",
                        "runtime config.json is missing %r; the app cannot configure itself" % key,
                        config.rel,
                        find_line(config.text, key),
                    )
                )
        for key in ("version", "commit"):
            if dig(data, "build", key) in (None, ""):
                findings.append(
                    Finding(
                        "config-schema-validated",
                        "runtime config.json is missing build.%s; the release cannot be identified" % key,
                        config.rel,
                        find_line(config.text, "build"),
                    )
                )
    schema = tree.first("schema")
    if schema is None:
        findings.append(
            Finding(
                "config-schema-validated",
                "no config.schema.json; the runtime config must be validated against a schema",
                "config.schema.json",
                1,
            )
        )
    else:
        try:
            data = parse_jsonc(schema.text)
        except ValueError:
            data = None
        required = data.get("required") if isinstance(data, dict) else None
        required = [str(item) for item in required] if isinstance(required, list) else []
        for key in ("apiBaseUrl", "build"):
            if key not in required:
                findings.append(
                    Finding(
                        "config-schema-validated",
                        "config.schema.json does not require %r" % key,
                        schema.rel,
                        find_line(schema.text, "required"),
                    )
                )
        build_required = dig(data, "properties", "build", "required")
        build_required = [str(item) for item in build_required] if isinstance(build_required, list) else []
        for key in ("version", "commit"):
            if key not in build_required:
                findings.append(
                    Finding(
                        "config-schema-validated",
                        "config.schema.json does not require build.%s" % key,
                        schema.rel,
                        find_line(schema.text, "required"),
                    )
                )
    boot = tree.first("boot")
    if boot is None:
        findings.append(
            Finding(
                "config-schema-validated",
                "no runtime config loader; the app must parse config.json strictly at boot",
                "src/boot.ts",
                1,
            )
        )
    else:
        if ".strict()" not in boot.text:
            findings.append(
                Finding(
                    "config-schema-validated",
                    "the runtime config is not parsed strictly; invalid config must fail fast",
                    boot.rel,
                    find_line(boot.text, "parse("),
                )
            )
        if ".parse(" not in boot.text:
            findings.append(
                Finding(
                    "config-schema-validated",
                    "the runtime config is never parsed against a schema",
                    boot.rel,
                    1,
                )
            )
    return findings


def rule_cache_headers_correct(tree: Tree) -> List[Finding]:
    """§5.1/App. B: immutable assets, revalidated entrypoints."""
    findings: List[Finding] = []
    blocks = header_blocks(tree)
    if not blocks:
        findings.append(
            Finding(
                "cache-headers-correct",
                "no header configuration found (expected _headers, nginx.conf or firebase.json)",
                "_headers",
                1,
            )
        )
        return findings
    assets = matching_block(blocks, "/assets/app.js")
    value = cache_control(assets)
    age = max_age(value)
    if not value:
        findings.append(
            Finding(
                "cache-headers-correct",
                "no Cache-Control for /assets/*; hashed assets need an explicit policy",
                assets.source if assets else "_headers",
                assets.lines.get("cache-control", 1) if assets else 1,
            )
        )
    else:
        if age is None or age < 31536000:
            findings.append(
                Finding(
                    "cache-headers-correct",
                    "Cache-Control for /assets/* is %r; hashed assets are cached for a year" % value,
                    assets.source if assets else "_headers",
                    assets.lines.get("cache-control", 1) if assets else 1,
                )
            )
        if "immutable" not in value:
            findings.append(
                Finding(
                    "cache-headers-correct",
                    "Cache-Control for /assets/* is %r; it must be immutable" % value,
                    assets.source if assets else "_headers",
                    assets.lines.get("cache-control", 1) if assets else 1,
                )
            )
    for entry in ENTRYPOINTS:
        block = matching_block(blocks, entry)
        value = cache_control(block)
        if not value:
            findings.append(
                Finding(
                    "cache-headers-correct",
                    "no Cache-Control for %s; the entrypoint must be revalidated" % entry,
                    block.source if block else "_headers",
                    block.lines.get("cache-control", 1) if block else 1,
                )
            )
            continue
        age = max_age(value)
        if "no-cache" not in value and not (age is not None and age == 0):
            findings.append(
                Finding(
                    "cache-headers-correct",
                    "Cache-Control for %s is %r; entrypoints are revalidated, not cached" % (entry, value),
                    block.source if block else "_headers",
                    block.lines.get("cache-control", 1) if block else 1,
                )
            )
    return findings


def rule_security_headers_present(tree: Tree) -> List[Finding]:
    """§6/App. B: the edge carries the security headers and a strict CSP."""
    findings: List[Finding] = []
    blocks = header_blocks(tree)
    if not blocks:
        findings.append(
            Finding(
                "security-headers-present",
                "no header configuration found (expected _headers, nginx.conf or firebase.json)",
                "_headers",
                1,
            )
        )
        return findings
    block = matching_block(blocks, "/index.html")
    source = block.source if block else "_headers"

    def line_of(key: str) -> int:
        return block.lines.get(key, 1) if block else 1

    hsts = block.headers.get("strict-transport-security", "") if block else ""
    if not hsts:
        findings.append(
            Finding("security-headers-present", "no Strict-Transport-Security header", source, line_of("strict-transport-security"))
        )
    else:
        age = max_age(hsts)
        if age is None or age < 31536000:
            findings.append(
                Finding(
                    "security-headers-present",
                    "Strict-Transport-Security is %r; the minimum is max-age=31536000" % hsts,
                    source,
                    line_of("strict-transport-security"),
                )
            )
        if "includesubdomains" not in hsts.lower():
            findings.append(
                Finding(
                    "security-headers-present",
                    "Strict-Transport-Security is %r; includeSubDomains is required" % hsts,
                    source,
                    line_of("strict-transport-security"),
                )
            )
    nosniff = block.headers.get("x-content-type-options", "") if block else ""
    if nosniff.lower() != "nosniff":
        findings.append(
            Finding(
                "security-headers-present",
                "X-Content-Type-Options is %r; it must be nosniff" % nosniff,
                source,
                line_of("x-content-type-options"),
            )
        )
    if not (block.headers.get("referrer-policy", "") if block else ""):
        findings.append(
            Finding("security-headers-present", "no Referrer-Policy header", source, line_of("referrer-policy"))
        )
    if not (block.headers.get("permissions-policy", "") if block else ""):
        findings.append(
            Finding("security-headers-present", "no Permissions-Policy header", source, line_of("permissions-policy"))
        )
    csp = block.headers.get("content-security-policy", "") if block else ""
    if not csp:
        findings.append(
            Finding("security-headers-present", "no Content-Security-Policy header", source, line_of("content-security-policy"))
        )
    else:
        for bad in ("unsafe-inline", "unsafe-eval"):
            if bad in csp:
                findings.append(
                    Finding(
                        "security-headers-present",
                        "the CSP allows %r; use a nonce or a hash instead" % bad,
                        source,
                        line_of("content-security-policy"),
                    )
                )
        if "frame-ancestors 'none'" not in csp:
            findings.append(
                Finding(
                    "security-headers-present",
                    "the CSP does not set frame-ancestors 'none'",
                    source,
                    line_of("content-security-policy"),
                )
            )
        if "object-src 'none'" not in csp:
            findings.append(
                Finding(
                    "security-headers-present",
                    "the CSP does not set object-src 'none'",
                    source,
                    line_of("content-security-policy"),
                )
            )
    admin = matching_block(blocks, "/admin/console")
    robots = admin.headers.get("x-robots-tag", "") if admin else ""
    if "noindex" not in robots:
        findings.append(
            Finding(
                "security-headers-present",
                "the admin surface carries no X-Robots-Tag: noindex",
                admin.source if admin else source,
                admin.lines.get("x-robots-tag", 1) if admin else 1,
            )
        )
    return findings


def rule_version_skew_retained(tree: Tree) -> List[Finding]:
    """§5.2/§5.3: old assets are retained, purges touch the entrypoints only."""
    findings: List[Finding] = []
    version = tree.first("version")
    if version is None:
        findings.append(
            Finding(
                "version-skew-retained",
                "no version.json; the client cannot tell which release it is running",
                "version.json",
                1,
            )
        )
    else:
        try:
            data = parse_jsonc(version.text)
        except ValueError:
            data = None
        for key in ("version", "commit", "minApi"):
            if dig(data, key) in (None, ""):
                findings.append(
                    Finding(
                        "version-skew-retained",
                        "version.json is missing %r; clients need it to recover from a skew" % key,
                        version.rel,
                        find_line(version.text, key),
                    )
                )
    deploy = tree.first("deploy")
    if deploy is None:
        findings.append(
            Finding(
                "version-skew-retained",
                "no deploy.yaml; the retention and purge policy is undefined",
                "deploy.yaml",
                1,
            )
        )
        return findings
    try:
        data = parse_yaml(deploy.text)[0]
    except Exception as exc:  # noqa: BLE001 - the parse error is the finding
        findings.append(
            Finding(
                "version-skew-retained",
                "deploy.yaml does not parse: %s" % getattr(exc, "message", str(exc)),
                deploy.rel,
                1,
            )
        )
        return findings
    retained = number(dig(data, "release", "retention", "previous_releases"))
    if retained is None or retained < 1:
        findings.append(
            Finding(
                "version-skew-retained",
                "the release retains %s previous releases; an old shell needs the assets of the last few"
                % ("" if retained is None else retained),
                deploy.rel,
                find_line(deploy.text, "previous_releases"),
            )
        )
    purge = dig(data, "release", "purge", "paths")
    purge = [str(item) for item in purge] if isinstance(purge, list) else []
    if not purge:
        findings.append(
            Finding(
                "version-skew-retained",
                "the release purges nothing; only the entrypoints are invalidated",
                deploy.rel,
                find_line(deploy.text, "purge"),
            )
        )
    for path in purge:
        if path not in ENTRYPOINTS:
            findings.append(
                Finding(
                    "version-skew-retained",
                    "the release purges %s; only %s may be invalidated" % (path, ", ".join(ENTRYPOINTS)),
                    deploy.rel,
                    find_line(deploy.text, path),
                )
            )
    pruning = dig(data, "release", "prune", "assets_older_than")
    if pruning:
        findings.append(
            Finding(
                "version-skew-retained",
                "the release prunes assets older than %s; deleting old assets 404s an open tab" % pruning,
                deploy.rel,
                find_line(deploy.text, "assets_older_than"),
            )
        )
    return findings


def rule_build_budgets_enforced(tree: Tree) -> List[Finding]:
    """§3.2/§10: budgets are declared and enforced as a failing CI step."""
    findings: List[Finding] = []
    budgets = tree.first("budgets")
    if budgets is None:
        findings.append(
            Finding(
                "build-budgets-enforced",
                "no budgets.json; the bundle and Web Vitals budgets are undefined",
                "budgets.json",
                1,
            )
        )
    else:
        try:
            data = parse_jsonc(budgets.text)
        except ValueError:
            data = None
        shell = number(dig(data, "appShell", "gzipKb"))
        if shell is None:
            findings.append(
                Finding(
                    "build-budgets-enforced",
                    "budgets.json declares no app-shell gzip budget",
                    budgets.rel,
                    find_line(budgets.text, "appShell"),
                )
            )
        elif shell > 200:
            findings.append(
                Finding(
                    "build-budgets-enforced",
                    "the app-shell gzip budget is %g KB; the ceiling is 200 KB" % shell,
                    budgets.rel,
                    find_line(budgets.text, "gzipKb"),
                )
            )
        for key, ceiling, unit in (("lcpMs", 2500, "ms"), ("inpMs", 200, "ms"), ("cls", 0.1, "")):
            value = number(dig(data, "webVitals", key))
            if value is None:
                findings.append(
                    Finding(
                        "build-budgets-enforced",
                        "budgets.json declares no Web Vitals threshold for %s" % key,
                        budgets.rel,
                        find_line(budgets.text, "webVitals"),
                    )
                )
            elif value > ceiling:
                findings.append(
                    Finding(
                        "build-budgets-enforced",
                        "the %s budget is %g%s; the ceiling is %g%s" % (key, value, unit, ceiling, unit),
                        budgets.rel,
                        find_line(budgets.text, key),
                    )
                )
    workflows = tree.workflows()
    if not workflows:
        findings.append(
            Finding(
                "build-budgets-enforced",
                "no CI workflow; the budget check cannot be enforced",
                ".github/workflows/deploy.yml",
                1,
            )
        )
    else:
        if not any(re.search(r"budget", f.text, re.I) for f in workflows):
            findings.append(
                Finding(
                    "build-budgets-enforced",
                    "no CI step runs the budget check; a regression would ship silently",
                    workflows[0].rel,
                    1,
                )
            )
    return findings


def rule_artifact_signed_checksummed(tree: Tree) -> List[Finding]:
    """§3.2/§14: checksummed, SBOM'd, signed and verified before publishing."""
    findings: List[Finding] = []
    checksums = tree.first("checksums")
    if checksums is None:
        findings.append(
            Finding(
                "artifact-signed-checksummed",
                "no checksums.sha256; the artifact is not checksummed",
                "checksums.sha256",
                1,
            )
        )
    else:
        listed = set()
        for number, raw in enumerate(checksums.text.splitlines(), 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(None, 1)
            if len(parts) == 2:
                listed.add(parts[1].lstrip("*").strip())
        for scanned in tree.dist_files():
            if scanned.rel not in listed:
                findings.append(
                    Finding(
                        "artifact-signed-checksummed",
                        "%s is not covered by checksums.sha256" % scanned.rel,
                        checksums.rel,
                        find_line(checksums.text, scanned.rel),
                    )
                )
    if tree.first("sbom") is None:
        findings.append(
            Finding(
                "artifact-signed-checksummed",
                "no sbom.cdx.json; the release ships no SBOM",
                "sbom.cdx.json",
                1,
            )
        )
    workflows = tree.workflows()
    if not workflows:
        findings.append(
            Finding(
                "artifact-signed-checksummed",
                "no CI workflow; the artifact cannot be signed and verified",
                ".github/workflows/deploy.yml",
                1,
            )
        )
    else:
        text = "\n".join(f.text for f in workflows)
        if "cosign" not in text:
            findings.append(
                Finding(
                    "artifact-signed-checksummed",
                    "the CI workflow never signs the artifact (cosign sign-blob)",
                    workflows[0].rel,
                    1,
                )
            )
        if "cosign" in text and "verify" not in text:
            findings.append(
                Finding(
                    "artifact-signed-checksummed",
                    "the CI workflow signs the artifact but never verifies it before publishing",
                    workflows[0].rel,
                    1,
                )
            )
    return findings


def rule_rollback_health_gates(tree: Tree) -> List[Finding]:
    """§8.1/§8.3/App. H: smoke, gates, gradual rollout, rollback."""
    findings: List[Finding] = []
    workflows = tree.workflows()
    if not workflows:
        findings.append(
            Finding(
                "rollback-health-gates",
                "no CI workflow; the release flow is undefined",
                ".github/workflows/deploy.yml",
                1,
            )
        )
    else:
        text = "\n".join(f.text for f in workflows)
        if not re.search(r"smoke", text, re.I):
            findings.append(
                Finding(
                    "rollback-health-gates",
                    "the release never smokes the uploaded version's own URL",
                    workflows[0].rel,
                    1,
                )
            )
        if not re.search(r"\b(gate|gates|rum|baseline)\b", text, re.I):
            findings.append(
                Finding(
                    "rollback-health-gates",
                    "the rollout has no health gate; stale metrics must halt it",
                    workflows[0].rel,
                    1,
                )
            )
        if not re.search(r"gradual|canary|percentage", text, re.I):
            findings.append(
                Finding(
                    "rollback-health-gates",
                    "the release switches to 100%% at once; use a gradual rollout",
                    workflows[0].rel,
                    1,
                )
            )
        if not re.search(r"rollback", text, re.I):
            findings.append(
                Finding(
                    "rollback-health-gates",
                    "the workflow has no rollback step; re-pointing the alias is the rollback",
                    workflows[0].rel,
                    1,
                )
            )
    runbook = tree.first("rollback")
    if runbook is None:
        findings.append(
            Finding(
                "rollback-health-gates",
                "no ROLLBACK.md; the rollback is not written down",
                "ROLLBACK.md",
                1,
            )
        )
    else:
        text = runbook.text
        for needle, what in (
            (r"re-?point", "the re-point to the previous release"),
            (r"verif", "the verification step"),
            (r"incident", "the incident note"),
        ):
            if not re.search(needle, text, re.I):
                findings.append(
                    Finding(
                        "rollback-health-gates",
                        "ROLLBACK.md does not state %s" % what,
                        runbook.rel,
                        1,
                    )
                )
    return findings


TREE_RULES = (
    rule_assets_immutable_hashed,
    rule_no_secrets_in_dist,
    rule_config_schema_validated,
    rule_cache_headers_correct,
    rule_security_headers_present,
    rule_version_skew_retained,
    rule_build_budgets_enforced,
    rule_artifact_signed_checksummed,
    rule_rollback_health_gates,
)


# --------------------------------------------------------------------------
# Content-level checks (used by scripts/check-examples.py)
# --------------------------------------------------------------------------

CSP_MARKERS = ("default-src",)


def scan_text(text: str, rel: str) -> List[Finding]:
    """Scan a standalone document (an example block in the docs).

    The tree-scoped rules need a whole deploy to judge; a block carries only
    one file. What a block can be judged on is what it says on its own: a
    secret-shaped value, a CSP that opens the page, and a cache policy that
    caches a mutable entrypoint.
    """
    findings: List[Finding] = []
    for pattern, what in SECRET_PATTERNS:
        match = pattern.search(text)
        if match:
            findings.append(
                Finding(
                    "no-secrets-in-dist",
                    "the example embeds %s; only public identifiers may ship" % what,
                    rel,
                    find_line(text, match.group(0)),
                )
            )
    data: Any = None
    parsed = False
    stripped = text.strip()
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            data = parse_jsonc(text)
            parsed = True
        except ValueError:
            data = None
    if not parsed and re.search(r"^\s*[\w.-]+\s*:", text, re.M):
        try:
            data = parse_yaml(text)[0]
            parsed = True
        except Exception:  # noqa: BLE001 - a block that does not parse is reported by the caller
            data = None
    if parsed:
        for key, value in secret_fields(data):
            findings.append(
                Finding(
                    "no-secrets-in-dist",
                    "config field %r holds a secret-shaped value; move it to the API" % key,
                    rel,
                    find_line(text, key),
                )
            )
        for name, value, source in _named_headers(data):
            lowered = name.lower()
            if lowered == "content-security-policy":
                findings.extend(_csp_findings(value, rel, find_line(text, name)))
            elif lowered == "cache-control":
                findings.extend(_cache_findings(value, rel, find_line(text, name), source))
    return findings


def _named_headers(data: Any) -> List[Tuple[str, str, str]]:
    """(name, value, source) triples for the header shapes a block can carry."""
    found: List[Tuple[str, str, str]] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            source = ""
            for key in ("source", "path", "pattern"):
                if isinstance(node.get(key), str):
                    source = node[key]
                    break
            if isinstance(node.get("key"), str) and isinstance(node.get("value"), str):
                found.append((node["key"], node["value"], source))
            for key, value in node.items():
                if isinstance(value, str) and key.lower() in ("cache-control", "content-security-policy"):
                    found.append((key, value, source))
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(data)
    return found


def _csp_findings(value: str, rel: str, line: int) -> List[Finding]:
    findings: List[Finding] = []
    for bad in ("unsafe-inline", "unsafe-eval"):
        if bad in value:
            findings.append(
                Finding(
                    "security-headers-present",
                    "the CSP allows %r; use a nonce or a hash instead" % bad,
                    rel,
                    line,
                )
            )
    if "frame-ancestors 'none'" not in value:
        findings.append(
            Finding(
                "security-headers-present",
                "the CSP does not set frame-ancestors 'none'",
                rel,
                line,
            )
        )
    if "object-src 'none'" not in value:
        findings.append(
            Finding(
                "security-headers-present",
                "the CSP does not set object-src 'none'",
                rel,
                line,
            )
        )
    return findings


def _cache_findings(value: str, rel: str, line: int, source: str) -> List[Finding]:
    findings: List[Finding] = []
    age = max_age(value)
    if source in ENTRYPOINTS or source.endswith("index.html"):
        if "no-cache" not in value and not (age is not None and age == 0):
            findings.append(
                Finding(
                    "cache-headers-correct",
                    "Cache-Control for %s is %r; entrypoints are revalidated, not cached"
                    % (source or "the entrypoint", value),
                    rel,
                    line,
                )
            )
        return findings
    if age is not None and age >= 31536000 and "immutable" not in value:
        findings.append(
            Finding(
                "cache-headers-correct",
                "Cache-Control is %r; a year-long cache must be immutable" % value,
                rel,
                line,
            )
        )
    return findings


# --------------------------------------------------------------------------
# Tree scanning
# --------------------------------------------------------------------------


def scan_tree(tree: Tree) -> List[Finding]:
    findings: List[Finding] = []
    for rule in TREE_RULES:
        findings.extend(rule(tree))
    return findings


def read_tree(path: Path, rel_label: str) -> Tree:
    tree = Tree()
    if path.is_file():
        candidates = [path]
        base = path.parent
    else:
        candidates = [p for p in sorted(path.rglob("*")) if p.is_file()]
        base = path
    for candidate in candidates:
        try:
            text = candidate.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        rel = _relative(rel_label, candidate, base)
        tree.files.append(ScannedFile(rel=rel, path=candidate, text=text, role=classify(rel)))
    return tree


def _relative(label: str, path: Path, base: Path) -> str:
    """The path a finding is reported under.

    Inside a scanned tree the path is relative to the tree root, so a
    checksum manifest can name `dist/index.html` and be matched. Outside one
    it is relative to the repository, so a finding names its file in place.
    """
    for root in (base, REPO_ROOT):
        try:
            return path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            continue
    return path.name if label == "scan" else "%s/%s" % (label, path.name)


def scan_paths(paths: Sequence[Path], rel_label: str = "scan") -> List[Finding]:
    tree = Tree()
    for path in paths:
        tree.files.extend(read_tree(path, rel_label).files)
    return scan_tree(tree)


def scan_path(path: Path, rel_label: str = "scan") -> List[Finding]:
    return scan_paths([path], rel_label)


# --------------------------------------------------------------------------
# The fixture matrix
# --------------------------------------------------------------------------


def selftest(fixtures_root: Path) -> Tuple[List[str], List[str]]:
    """Run the fixture matrix. Return (table lines, failure messages)."""
    rows: List[Dict[str, str]] = []
    failures: List[str] = []
    for rule in RULES:
        for label, must_fire in (("failing", True), ("passing", False)):
            directory = fixtures_root / rule.id / label
            if not directory.is_dir():
                rows.append({"rule": rule.id, "section": rule.section, "fixture": label, "status": "MISSING"})
                failures.append("%s/%s: fixtures missing" % (rule.id, label))
                continue
            findings = scan_path(directory, rule.id)
            hit = any(f.rule == rule.id for f in findings)
            if must_fire and not hit:
                rows.append({"rule": rule.id, "section": rule.section, "fixture": label, "status": "MISSING"})
                failures.append("%s/%s: rule did not fire" % (rule.id, label))
            elif not must_fire and hit:
                rows.append({"rule": rule.id, "section": rule.section, "fixture": label, "status": "FIRED ON PASSING"})
                failures.append("%s/%s: rule fired on the passing fixture" % (rule.id, label))
            else:
                rows.append({"rule": rule.id, "section": rule.section, "fixture": label, "status": "ok"})
    w_rule = max([10] + [len(r["rule"]) for r in rows])
    w_section = max([7] + [len(r["section"]) for r in rows])
    w_fixture = max([7] + [len(r["fixture"]) for r in rows])
    lines = [
        "%s  %s  %s  status" % ("rule".ljust(w_rule), "section".ljust(w_section), "fixture".ljust(w_fixture)),
        "%s  %s  %s  ------" % ("-" * w_rule, "-" * w_section, "-" * w_fixture),
    ]
    lines.extend(
        "%s  %s  %s  %s" % (r["rule"].ljust(w_rule), r["section"].ljust(w_section), r["fixture"].ljust(w_fixture), r["status"])
        for r in rows
    )
    return lines, failures


def format_finding(f: Finding) -> str:
    return "%s:%d: [%s] %s" % (f.path, f.line or 1, f.rule, f.message)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="beautiful-devops-frontend policy engine")
    parser.add_argument("paths", nargs="*", type=Path, help="files or directories to scan")
    parser.add_argument("--selftest", action="store_true", help="run the fixture matrix")
    args = parser.parse_args(argv)
    if args.selftest:
        lines, failures = selftest(REPO_ROOT / "lints" / "fixtures")
        sys.stdout.write("\n".join(lines) + "\n")
        if failures:
            for failure in failures:
                sys.stderr.write("check-lints: %s\n" % failure)
            return 1
        sys.stdout.write("\n%d rules fire on failing and stay silent on passing\n" % len(RULES))
        return 0
    findings: List[Finding] = []
    files: List[Path] = []
    for path in args.paths:
        if path.is_dir():
            files.extend(sorted(p for p in path.rglob("*") if p.is_file()))
        else:
            files.append(path)
    for path in files:
        findings.extend(scan_path(path))
    for f in findings:
        sys.stdout.write(format_finding(f) + "\n")
    sys.stdout.write("\n%d findings across %d files\n" % (len(findings), len(files)))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
