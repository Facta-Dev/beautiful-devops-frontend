"""Shared helpers: load the repo's scripts by path.

The gates live in `scripts/` and the engine in `lints/`; the tests import
them by path so they run against the real files rather than a copy.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "scripts"
LINTS = REPO_ROOT / "lints"


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load %s" % path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def load_engine() -> Any:
    return _load("devops_frontend_engine", LINTS / "engine.py")


def load_check_skill() -> Any:
    return _load("devops_frontend_check_skill", SCRIPTS / "check-skill.py")


def load_check_examples() -> Any:
    return _load("devops_frontend_check_examples", SCRIPTS / "check-examples.py")


def load_packager() -> Any:
    return _load("devops_frontend_packager", SCRIPTS / "package-openai-plugin.py")
