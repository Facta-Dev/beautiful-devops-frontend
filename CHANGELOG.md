# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## 2026-12-14

### Added
- The `deployed-aeo-auditor` agent (`.claude/agents/client/`): audits the
  deployed surface the way an AI answer engine sees it - AI-crawler access,
  noindexed app routes, pre-rendered public pages, shipable meta/OG/JSON-LD -
  and returns the two-half AEO score with ranked fixes. Adapted from the ei2
  `gtm-website-aeo-audit` methodology (MIT); see `CREDITS.md`.

### Changed
- The `cloud-deploy-reviewer` agent (`.claude/agents/core/`) joined the kit:
  one platform reviewer for the four hosting targets the deploy play's
  recipes define - Cloudflare Workers static assets, AWS S3 + CloudFront,
  GCP/Azure, self-hosted Nginx - returning BLOCK/WARN/PASS findings tagged
  per target with an APPROVE/BLOCK verdict. Authored from this repo's
  `PLAYBOOK_DEVOPS_FRONTEND.md` contract (§4.1-§4.5 hosting targets and
  recipes, §5-§6 caching and headers, Appendices A-H); no ei2 provenance.
- The sibling registry was updated to the twenty-one-implementation series:
  beautiful-devops-cli, beautiful-devops-extension and beautiful-devops-mobile
  joined the Beautiful set, in the playbook routing rule
  (`.claude/rules/playbooks.md`) and the README Siblings section.
- The eval-runner grader front matter was normalized to the `focus` enum the
  installed CLI accepts (`focus: trace`), so every eval grader parses on CLI
  2.1.x.
- Established the changelog convention: every change to this repository
  ships a dated entry here in the same change; README.md carries the
  synthesis and link.
- DigitalOcean joined the deploy recipes as `PLAYBOOK_DEVOPS_FRONTEND.md` §4.8
  (App Platform static or Spaces + CDN; INFRA D1/D3/Appendix D name DO as a
  first-class substrate): `cloud-deploy-reviewer` audits both DO shapes alongside
  Cloudflare/AWS/GCP/Azure/self-hosted; the kit copy and the pack mirror ship the
  same recipe.

## [0.1.1] - 2026-12-06

### Added
- Handoff from the application build (beautiful-react / frontend) and the
  one-artifact rule in the deploy contract.

## [Unreleased]

## [0.1.2] - 2026-12-14

Released with this date's content: see the details below.


- Added an Open Code Review (`ocr`) pre-pass to the `review` skill: `ocr delegate preview|rule` selects the reviewable files and seeds the rule set, and a native `ocr review --model <tier>` pass can fold its line-level findings into the verdict.
## [0.1.0] - 2026-12-05

### Added

- `devops-frontend-best-practices`: the frontend deployment contract - build
  once and configure at runtime, content-hashed immutable assets with a tiny
  revalidated entrypoint, atomic versioned releases with instant rollback,
  the browser treated as untrusted, a strict CSP and the security headers at
  the edge, previews per pull request, real-user measurement, bundle budgets,
  a signed artifact, and OIDC deploys. Five reference digests: hosting and
  the edge, caching and version skew, security headers and CSP, release,
  rollout and observability, and the review checklist.
- `devops-frontend-port`: moving an existing web deploy into the contract -
  the source-state inventory, behaviour before convenience, the moves, and
  the `PORTING.md` template.
- `devops-frontend-review`: reviewing a web deploy - the fixed priority
  order, the per-surface checks, the procedure, the report format, and the
  anti-pattern cheat sheet.
- The policy pack: a stdlib-only Python engine with nine rules, one per
  machine-checkable playbook rule, each with a failing and a passing
  fixture, plus a `--selftest` matrix and the per-host coverage table in
  `lints/README.md`.
- The four gates: `scripts/check-skill.py`, `scripts/check-lints.sh`,
  `scripts/check-examples.py` and the pytest suite, wired into CI.
- The plugin manifests for Claude Code, the ChatGPT / Codex Plugins
  Directory and the portable agent marketplace, and the reproducible ZIP
  builder.
- The agent kit plane: the agents, commands and kit skills, the memory-first
  rule and the playbook routing entry.

[Unreleased]: https://github.com/Facta-Dev/beautiful-devops-frontend/compare/v0.1.2...HEAD
[0.1.1]: https://github.com/Facta-Dev/beautiful-devops-frontend/compare/v0.1.0...v0.1.1
[0.1.2]: https://github.com/Facta-Dev/beautiful-devops-frontend/compare/v0.1.1...v0.1.2
[0.1.0]: https://github.com/Facta-Dev/beautiful-devops-frontend/releases/tag/v0.1.0
