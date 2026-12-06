# MEMORY.md - beautiful-devops-frontend

Durable operational memory for this repo: decisions, constraints and
pointers. One fact per line under the right heading; no transcripts, no
secrets.

## Protocol

This repo follows the memory-ops rule (`.claude/rules/memory-ops.md`):
for structural questions consult the indexes before grep/read - CodeGraph
(`.codegraph/`, `codegraph explore "<question>"`) and Graphify
(`graphify-out/graph.json`, `graphify query "<question>"`). The
knowledge-sync hook keeps both fresh after edits.

## Decisions

- Skills pack, not a product: three published skills teach and enforce the
  frontend deployment contract; no runtime, no `mcp.json` and no hosting
  account ship here.
- Source of truth is the playbook repo, not this repo:
  `PLAYBOOK_DEVOPS_FRONTEND.md` (reviewed 2026-11-19, depends on MASTER,
  DEVOPS_INFRA, FRONTEND, SECURITY, TESTS, URLS, AUDIT); skill sections cite
  playbook sections, and dated claims carry the playbook's `(verify)` marks.
- The policy pack is stdlib Python on purpose: no conftest, OPA, IaC scanner
  or host CLI in CI; each rule maps 1:1 to a playbook section and is designed
  to port to a host-side checker (a CloudFront or WAF policy, or an IaC
  scanner), with the harness as the gate that proves the rules fire.
- The engine reads the deploy surface, not a document model: the file's role
  comes from its path (`_headers`, `nginx.conf`, `firebase.json`,
  `dist/assets/**`, `deploy.yaml`, `.github/workflows/**`), and the header
  rules read three host shapes so a host swap does not silently drop the
  headers.
- Three skills, not five: the playbook's §15 names five skills
  (`new-web-deploy`, `csp-review`, `cache-policy-check`,
  `release-readiness-web`, `rum-regression-analysis`) and the series
  convention is three. All five are covered by section; the mapping is in
  the review skill's last section and in the README.
- The YAML-subset parser in `scripts/check-skill.py` is reused by the
  engine via a patched sequence branch (`lints/engine.py`), so a CI
  workflow's `- name: build` items parse as maps.

## Constraints

- SKILL.md bodies stay under 500 lines; longer material goes to `references/`
  digests, all linked from the skill.
- Every rule in `lints/engine.py` keeps a failing fixture that fires and a
  passing fixture that stays silent; `scripts/check-lints.sh` fails on any
  gap. A rule firing on another rule's fixture is fine.
- YAML, JSON and JSONC blocks in the README, CONTRIBUTING, `examples/` and
  the skills must parse and stay silent under the engine, or carry a skip
  reason in `scripts/examples.json`; blocks in other languages need a skip
  reason too, because an unrecorded block is an error, not a silent pass.
  `first_line` pins the block order.
- The gates are pytest-based (`python3 -m pytest tests -q`). The tests use
  `unittest.TestCase` classes so the unittest discovery used by the other
  packs still collects them.
- Four gates green before push: `check-skill.py`, `check-examples.py`,
  `check-lints.sh`, `python3 -m pytest tests -q`.

## Pointers

- Playbooks: `ai-coding-playbook/PLAYBOOK_DEVOPS_FRONTEND.md` (+ MASTER,
  DEVOPS_INFRA, FRONTEND, SECURITY, TESTS, URLS, AUDIT, CLAUDE_CODE).
- The playbook's copies are in `playbooks/`, byte-identical to the playbook
  repo's files; they are read-only here, never edited.
- Sibling with the shared plane and manifest shape: `work/beautiful-devops`.
- Eval layout: `case.yaml` (`schema_version`, `name`, `expected_outcome`),
  `prompt.md` (tags, max_turns, timeout_seconds), `graders/NN-slug.md`
  (type, focus, weight), `files/` + `place-files.sh`.
