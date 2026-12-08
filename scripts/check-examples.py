#!/usr/bin/env python3
"""Check that every example block in the skills and docs is valid.

A block in a validated language (YAML, JSON, JSONC) must parse, and every
policy rule in lints/engine.py must stay silent on it. A block in any other
language (nginx config, a CSP header, a shell command) cannot be judged on
its own: scripts/examples.json gives it a skip reason, and a block with no
ledger entry is an error rather than a silent pass. The first_line pin makes
block reordering detectable, so a moved or edited block fails the check until
the ledger is updated.

Blocks quoted from the worked review (examples/review-web-deploy.md) carry a
skip reason naming the finding they show. Errors are reported against the
markdown line.

Stdlib only, Python 3.9+. Exit 1 on any error.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
import textwrap
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

HARNESS = Path("scripts") / "examples.json"
ENGINE = Path("lints") / "engine.py"
DOC_GLOBS = (
    "README.md",
    "CONTRIBUTING.md",
    "examples/*.md",
    "skills/*/SKILL.md",
    "skills/*/references/*.md",
)
FENCE_RE = re.compile(r"^(\s*)(`{3,}|~{3,})\s*([^`\s]*)")
# The languages the engine can judge on its own.
VALIDATED_LANGS = ("yaml", "yml", "json", "jsonc")


@dataclass(frozen=True)
class Problem:
    path: str
    line: int
    level: str
    message: str


@dataclass
class Block:
    path: str
    line: int  # 1-based line of the first content line in the markdown file
    index: int  # 1-based position among the file's fenced blocks
    lang: str
    code: str
    skip: Optional[str] = None
    lines: Dict[int, Tuple[str, int]] = field(default_factory=dict)


def rel(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def format_problem(problem: Problem) -> str:
    prefix = "warning: " if problem.level == "warning" else ""
    return "%s:%d: %s%s" % (problem.path, problem.line, prefix, problem.message)


def summary_line(problems: Sequence[Problem], checked: int, skipped: int) -> str:
    errors = sum(1 for p in problems if p.level == "error")
    err_word = "error" if errors == 1 else "errors"
    return "%d %s, %d blocks validated, %d skipped" % (errors, err_word, checked, skipped)


def doc_files(root: Path) -> List[Path]:
    found = set()
    for pattern in DOC_GLOBS:
        for path in root.glob(pattern):
            if path.is_file() and "evals" not in path.parts:
                found.add(path)
    return sorted(found)


def find_blocks(root: Path, path: Path) -> List[Block]:
    """Return the fenced blocks in one markdown file, all languages."""
    blocks: List[Block] = []
    lines = path.read_text(encoding="utf-8").split("\n")
    fence: Optional[str] = None
    lang = ""
    start = 0
    body: List[str] = []
    for number, text in enumerate(lines, 1):
        match = FENCE_RE.match(text)
        if fence is None:
            if match:
                fence = match.group(2)
                lang = match.group(3).split(",")[0]
                start = number + 1
                body = []
            continue
        if match and match.group(2).startswith(fence[0]) and len(match.group(2)) >= len(fence) and not match.group(3):
            blocks.append(
                Block(
                    path=rel(root, path),
                    line=start,
                    index=len(blocks) + 1,
                    lang=lang,
                    code=textwrap.dedent("\n".join(body)),
                )
            )
            fence = None
            continue
        body.append(text)
    return blocks


def first_code_line(code: str) -> str:
    for text in code.split("\n"):
        if text.strip():
            return text.strip()
    return ""


SCRIPT_REPO = Path(__file__).resolve().parents[1]
_ENGINE = None


def load_engine(root: Path) -> None:
    """The policy engine ships with this repo's checker, whatever root is
    being scanned (tests scan temporary repos)."""
    global _ENGINE
    if _ENGINE is None:
        spec = importlib.util.spec_from_file_location("devops_frontend_engine", SCRIPT_REPO / ENGINE)
        if spec is None or spec.loader is None:
            raise RuntimeError("cannot load %s" % (SCRIPT_REPO / ENGINE))
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        _ENGINE = module
    return _ENGINE


def load_harness(root: Path) -> Tuple[Dict[str, Any], List[Problem]]:
    path = root / HARNESS
    if not path.exists():
        return {}, []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        return {}, [Problem(HARNESS.as_posix(), getattr(exc, "lineno", 1), "error", "invalid JSON: %s" % exc)]
    if not isinstance(data, dict):
        return {}, [Problem(HARNESS.as_posix(), 1, "error", "top level must be an object")]
    return data, []


def apply_harness(
    root: Path, blocks: List[Block], harness: Dict[str, Any]
) -> List[Problem]:
    """Attach skip reasons. Report harness drift."""
    problems: List[Problem] = []
    by_path: Dict[str, List[Block]] = {}
    for block in blocks:
        by_path.setdefault(block.path, []).append(block)
    harness_path = HARNESS.as_posix()
    files = harness.get("files") or {}
    if not isinstance(files, dict):
        files = {}
    for path, entry in files.items():
        if path not in by_path:
            problems.append(
                Problem(harness_path, 1, "error", "%s: file has no fenced blocks or does not exist" % path)
            )
            continue
        if not isinstance(entry, dict) or not isinstance(entry.get("blocks") or {}, dict):
            problems.append(
                Problem(harness_path, 1, "error", "%s: entry must be an object" % path)
            )
            continue
        for key, spec in (entry.get("blocks") or {}).items():
            try:
                index = int(key)
            except ValueError:
                problems.append(Problem(harness_path, 1, "error", "%s: block key %r is not a number" % (path, key)))
                continue
            if index < 1 or index > len(by_path[path]):
                problems.append(Problem(harness_path, 1, "error", "%s: no block #%d (file has %d)" % (path, index, len(by_path[path]))))
                continue
            if not isinstance(spec, dict):
                problems.append(
                    Problem(harness_path, 1, "error", "%s: block spec must be an object" % path)
                )
                continue
            block = by_path[path][index - 1]
            expected = (spec.get("first_line") or "").strip()
            actual = first_code_line(block.code)
            if expected != actual:
                problems.append(
                    Problem(
                        block.path,
                        block.line,
                        "error",
                        "block #%d does not match %s (expected first line %r, found %r); "
                        "blocks were added, moved, or edited, so update the ledger" % (index, harness_path, expected, actual),
                    )
                )
                block.skip = "ledger out of date"
                continue
            reason = str(spec.get("skip") or "").strip()
            if spec.get("skip") is not None:
                if not reason:
                    problems.append(
                        Problem(harness_path, 1, "error", "%s block #%d: skip needs a reason" % (path, index))
                    )
                    reason = "no reason"
                block.skip = reason
    return problems


def validate_blocks(root: Path, blocks: List[Block], defaults: Dict[str, str]) -> List[Problem]:
    """Parse and scan every block in a validated language."""
    problems: List[Problem] = []
    engine = load_engine(root)
    for block in blocks:
        if block.skip is not None:
            continue
        if block.lang not in VALIDATED_LANGS:
            # A block the engine cannot judge needs a recorded reason; a
            # silent pass would make the gate a no-op.
            reason = defaults.get(block.lang or "fenced", "")
            if not reason:
                problems.append(
                    Problem(
                        block.path,
                        block.line,
                        "error",
                        "%s block #%d has no skip reason in %s; a block the engine cannot judge "
                        "must say why" % (block.lang or "fenced", block.index, HARNESS.as_posix()),
                    )
                )
            continue
        try:
            if block.lang in ("json", "jsonc"):
                engine.parse_jsonc(block.code)
            else:
                engine.parse_yaml(block.code)
        except Exception as exc:  # noqa: BLE001 - the parse error is the finding
            problems.append(
                Problem(
                    block.path,
                    block.line,
                    "error",
                    "%s: %s" % (block.lang, getattr(exc, "message", str(exc))),
                )
            )
            continue
        findings = list(engine.scan_text(block.code, block.path))
        for offset, text in enumerate(block.code.split("\n")):
            if text.strip():
                block.lines[offset + 1] = (block.path, block.line + offset)
        for finding in findings:
            line_map = block.lines.get(finding.line, (block.path, block.line))
            problems.append(
                Problem(
                    line_map[0],
                    line_map[1],
                    "error",
                    "[%s] %s; fix the example, the engine, or add a skip reason to %s"
                    % (finding.rule, finding.message, HARNESS.as_posix()),
                )
            )
    return problems


def check_repo(root: Path) -> Tuple[List[Problem], int, int]:
    """Return (problems, validated block count, skipped block count)."""
    root = Path(root)
    harness, problems = load_harness(root)
    blocks: List[Block] = []
    for path in doc_files(root):
        blocks.extend(find_blocks(root, path))
    problems.extend(apply_harness(root, blocks, harness))
    defaults = harness.get("defaults") or {}
    if not isinstance(defaults, dict):
        defaults = {}
    to_check = [b for b in blocks if b.skip is None and b.lang in VALIDATED_LANGS]
    skipped = len(blocks) - len(to_check)
    problems.extend(validate_blocks(root, blocks, defaults))
    return problems, len(to_check), skipped


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check that every example block in the skills and docs is valid."
    )
    parser.add_argument(
        "root",
        nargs="?",
        default=".",
        help="repository root (default: current directory)",
    )
    parser.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="print findings as JSON",
    )
    args = parser.parse_args(argv)
    problems, checked, skipped = check_repo(Path(args.root))
    errors = sum(1 for p in problems if p.level == "error")
    if args.as_json:
        json.dump(
            {
                "ok": errors == 0,
                "error_count": errors,
                "validated": checked,
                "skipped": skipped,
                "summary": summary_line(problems, checked, skipped),
                "problems": [asdict(p) for p in problems],
            },
            sys.stdout,
            indent=2,
        )
        sys.stdout.write("\n")
    else:
        for problem in problems:
            sys.stdout.write(format_problem(problem) + "\n")
        sys.stdout.write(summary_line(problems, checked, skipped) + "\n")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
