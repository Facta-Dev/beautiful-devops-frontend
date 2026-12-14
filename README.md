# Beautiful DevOps Frontend

[![Check](https://github.com/Facta-Dev/beautiful-devops-frontend/actions/workflows/check.yml/badge.svg)](https://github.com/Facta-Dev/beautiful-devops-frontend/actions/workflows/check.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Skills that teach Claude Code to build, review and port **web frontend
deploys** - the build-once contract, immutable hashed assets, atomic
releases with instant rollback, a strict CSP at the edge, previews per pull
request, and a policy pack that proves every rule fires.

Distilled from
[`PLAYBOOK_DEVOPS_FRONTEND.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_FRONTEND.md)
in the [ai-coding-playbook](https://github.com/Facta-Dev/ai-coding-playbook)
repository.

![Beautiful DevOps Frontend](assets/icon.png)

### Changelog

Every change to this repository is recorded in [CHANGELOG.md](CHANGELOG.md) — Keep a Changelog format, dated entries, newest first (see CLAUDE.md for the convention). Latest, in one line: the sibling registry grew to the twenty-one-implementation series (beautiful-devops-cli/-extension/-mobile added), the eval graders' `focus` front matter was normalized to the `trace` enum the installed CLI accepts, and the `deployed-aeo-auditor` agent joined the kit, a Facta-Dev customization of the ei2 gtm-website-aeo-audit methodology; the `cloud-deploy-reviewer` platform agent was authored from the play's own contract, one reviewer for all four hosting targets (Cloudflare Workers static assets, S3 + CloudFront, GCP/Azure, self-hosted Nginx) with per-target BLOCK/WARN/PASS findings and an APPROVE/BLOCK verdict. Reviewed 2026-12-14: DigitalOcean is a first-class deploy target (play §4.8; INFRA D1/D3/Appendix D) and `cloud-deploy-reviewer` audits it.

## The three skills

| Skill | What it does | When it loads |
| --- | --- | --- |
| **`devops-frontend-best-practices`** | The contract for a frontend deploy: build once and configure at runtime, content-hashed immutable assets with a tiny revalidated entrypoint, atomic versioned releases with instant rollback, the browser treated as untrusted, a strict CSP and the security headers at the edge, previews per PR, real-user measurement, bundle budgets, a signed artifact, and OIDC deploys. | You add or change a frontend build, a hosting recipe (Cloudflare Workers static assets, S3+CloudFront, Firebase Hosting, Azure Static Web Apps, Netlify/Vercel, self-hosted Nginx), a `_headers` / `firebase.json` / `wrangler.jsonc` / `nginx.conf` file, a CI deploy workflow, a preview environment, a rollback runbook, or a bundle budget - or someone asks whether a web deploy is production-ready. |
| **`devops-frontend-port`** | Moves an existing deploy into the contract: one artifact instead of a rebuild per environment, a runtime `config.json` instead of baked values, hashed assets, a correct cache policy, a strict CSP, previews with a TTL, console-managed CDN and DNS moved into IaC, long-lived deploy tokens replaced by OIDC. Writes a `PORTING.md`. | Someone asks to adopt build-once, migrate hosting, add per-PR previews, replace baked environment values, fix mutable asset caching, move console-clicked CDN or DNS into IaC, or replace long-lived deploy tokens with OIDC - even if they do not say "port". |
| **`devops-frontend-review`** | Reviews a frontend deploy and returns a ranked report: secrets and data exposure first, then cache and version skew and the missing rollback, then CSP and header gaps, then build and release hygiene, then observability and cost. | Someone asks to review, audit or check a frontend deploy, a `dist/` layout, an edge config, a CSP, a cache policy, a deploy pipeline or a rollback runbook, or asks whether their web release is shippable - even if they do not say "review". |

The playbook's own §15 names five skills (`new-web-deploy`, `csp-review`,
`cache-policy-check`, `release-readiness-web`, `rum-regression-analysis`).
This pack keeps the series convention of three and covers all five by
section; the mapping is in the review skill's
[last section](skills/devops-frontend-review/SKILL.md).

## The policy pack

Nine machine-checkable rules, one per playbook section, each with a failing
fixture that fires and a passing fixture that stays silent. The engine is
stdlib-only Python 3.9+ and reads the surfaces a frontend deploy actually
has: `dist/`, `_headers`, `nginx.conf`, `firebase.json`, `wrangler.jsonc`,
`config.schema.json`, `src/boot.ts`, `budgets.json`, `deploy.yaml`,
`checksums.sha256`, `sbom.cdx.json`, `.github/workflows/` and `ROLLBACK.md`.

| Rule | Fires on | Passing fixture | Playbook |
| --- | --- | --- | --- |
| `assets-immutable-hashed` | a file under `dist/assets/` with no content hash in its name, or the entrypoint referencing an unhashed asset | `assets-immutable-hashed/passing` | §3.1, §3.2, §5.1 |
| `no-secrets-in-dist` | a private key, a live key or a secret-shaped config field in `dist/` | `no-secrets-in-dist/passing` | §3.2, §6 |
| `config-schema-validated` | a missing runtime config key, a schema that does not require it, or a config that is not parsed strictly | `config-schema-validated/passing` | §3.2, App. G |
| `cache-headers-correct` | `/assets/*` not immutable for a year, or an entrypoint cached for long | `cache-headers-correct/passing` | §5.1, App. B |
| `security-headers-present` | a missing HSTS, nosniff, Referrer-Policy or Permissions-Policy, a CSP with `unsafe-inline` or `unsafe-eval`, or an indexable admin surface | `security-headers-present/passing` | §6, App. B |
| `version-skew-retained` | old assets pruned at release, a purge that reaches past the entrypoints, or a `version.json` without `minApi` | `version-skew-retained/passing` | §5.2, §5.3 |
| `build-budgets-enforced` | a bundle or Web Vitals budget over its ceiling, or no CI step that runs the budget check | `build-budgets-enforced/passing` | §3.2, §10 |
| `artifact-signed-checksummed` | a `dist/` file missing from `checksums.sha256`, no SBOM, or an artifact that is signed but never verified | `artifact-signed-checksummed/passing` | §3.2, §14 |
| `rollback-health-gates` | no smoke test on the version URL, no health gate, an all-at-once switch, no rollback step, or a missing `ROLLBACK.md` | `rollback-health-gates/passing` | §8.1, §8.3, App. H |

Each rule maps one-to-one to a playbook section and is designed to port to a
host-side checker - a CloudFront or WAF policy, or an IaC scanner. The
Python harness is the gate that proves the rules fire. The per-host coverage
table and the porting notes are in [`lints/README.md`](lints/README.md).

## The playbook it implements

This pack implements
[`PLAYBOOK_DEVOPS_FRONTEND.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_FRONTEND.md)
(`DEVOPS_FRONTEND`, version 1.0.0, reviewed 2026-11-19), which depends on
[`PLAYBOOK_MASTER.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_MASTER.md),
[`PLAYBOOK_DEVOPS_INFRA.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_INFRA.md),
[`PLAYBOOK_FRONTEND.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_FRONTEND.md),
[`PLAYBOOK_SECURITY.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_SECURITY.md),
[`PLAYBOOK_TESTS.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_TESTS.md),
[`PLAYBOOK_URLS.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_URLS.md),
[`PLAYBOOK_AUDIT.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_AUDIT.md) and
[`PLAYBOOK_CLAUDE_CODE.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_CLAUDE_CODE.md).

The playbook governs; this repo implements it and never redefines it. A
divergence here is a bug in this repo, not a new rule.

## The gates

Four gates, all of them local and dependency-free:

```bash
python3 scripts/check-skill.py     # frontmatter, links, eval layout, manifests
bash scripts/check-lints.sh         # every rule fires on its failing fixture
python3 scripts/check-examples.py   # every doc example parses and is compliant
python3 -m pytest tests -q          # the test suite
```

CI runs all four on every push and pull request.

## Installing

**Claude Code**

Install it as a plugin so updates arrive with one command:

```bash
claude plugin install beautiful-devops-frontend --marketplace Facta-Dev/beautiful-devops-frontend
```

Inside a session, the same thing is:

```
/plugin marketplace add Facta-Dev/beautiful-devops-frontend
/plugin install beautiful-devops-frontend@beautiful-devops-frontend
```

This installs all three skills. They appear as
`/beautiful-devops-frontend:devops-frontend-best-practices`,
`/beautiful-devops-frontend:devops-frontend-review` and
`/beautiful-devops-frontend:devops-frontend-port`, though you rarely need
to call them, since they trigger on their own.

**ChatGPT / Codex**

Build the package and upload the ZIP to the Plugins Directory:

```bash
python3 scripts/package-openai-plugin.py
```

The build writes a reproducible `dist/beautiful-devops-frontend-<version>.zip`
with the manifest, the license, the privacy policy, the icon and the skills.
The eval cases are excluded: they are test fixtures with planted problems,
not instructions for the agent.

**By hand**

```bash
npx skills add Facta-Dev/beautiful-devops-frontend
```

Copy `skills/` into your agent's skills directory if you prefer. The skills
are plain Markdown and work in any agent that reads Agent Skills.

## The agent kit

The repo ships the standard kit plane under `.claude/`: the agents, the
slash commands and the kit skills from the playbook repo's frontend kit, the
memory-first rule, and the routing entry that names the playbook that
governs each change. Some agents in this pack are Facta-Dev customizations
of ei2 methodology agents (https://facta.dev/products/ei2), used under
their MIT license.

```bash
bash ~/ai-coding-playbook/scripts/claude-kit/configure-repo.sh . --check
```

## Toolchain

The repository is built and maintained with the same code-intelligence and
token stack as the Beautiful series, installed and wired by
[`ai-coding-playbook`](https://github.com/Facta-Dev/ai-coding-playbook):

| Tool | Role in this repository |
| --- | --- |
| [Archify](https://github.com/tt-a1i/archify) | Generates the repository diagrams in `docs/architecture/` as explorable HTML, typed JSON and SVG exports. |
| [Graphify](https://github.com/Graphify-Labs/graphify) | Builds the queryable knowledge graph at `graphify-out/graph.json`; `/graphify` and `graphify query` answer cross-file questions. |
| [CodeGraph](https://github.com/colbymchenry/codegraph) | Indexes symbols into `.codegraph/`; `codegraph explore`, `impact` and `affected` answer structural questions before grep. |
| [RTK](https://github.com/rtk-ai/rtk) | Token-optimized shell proxy: a `PreToolUse` hook rewrites commands and `rtk gain` reports the savings. |
| [Open Code Review](https://github.com/Facta-Dev/open-code-review) | Runs the deterministic review pre-pass: `ocr delegate` selects the reviewable files and rules, and `ocr review` adds line-level findings with a per-run model tier. |
| [claudectx](https://github.com/Horilla/claudectx) | Audits what the context loads and what it costs; `npx claudectx analyze` is read-only. |
| [Codebase Memory MCP](https://github.com/DeusData/codebase-memory-mcp) | Optional second code graph over MCP, with the startup timeouts its large binary needs. |
| [Understand Anything](https://github.com/Egonex-AI/Understand-Anything) | Codebase-comprehension plugin: layers, guided tours and the knowledge-graph dashboard. |
| [claude-code-cli-cost-tracker](https://github.com/Facta-Dev/claude-code-cli-cost-tracker) | Stop-hook accounting: per-model token totals, with USD, land in `.claude/costs.json`. |

`scripts/hooks/knowledge-sync.sh` runs `codegraph sync` and `graphify update`
after an edit and when a response ends; `scripts/hooks/cost-sync.sh` bills the
session. The `memory-ops` rule in `.claude/rules/memory-ops.md` makes the order
explicit: CodeGraph and Graphify before grep, the repository `MEMORY.md` before
re-deriving history. The indexes and the cost file are local to the checkout and
gitignored; nothing here is imported by the product build.

Install reference and the verified versions: [`PLAYBOOK_INSTALL.md` §4.2](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_INSTALL.md#42-code-intelligence-and-token-tools) and the [playbook README §4.4](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/README.md#44-the-ai-toolchain).

## Testing the skills

Each skill carries an eval case under `skills/<skill>/evals/`: a
`case.yaml`, a `prompt.md`, the input files, and one grader per assertion.

```bash
cd skills/devops-frontend-review/evals/review-web-deploy
claude plugin eval . --allow-tools Write,Edit,Bash --scaffold
```

These are real model runs and they are billed. A maintainer can run them for
you.

## Deploying a beautiful-react app

The application is built by [beautiful-react](https://github.com/Facta-Dev/beautiful-react)
under the frontend contract (`PLAYBOOK_FRONTEND.md`), not here. Build one
artifact and deploy the same bytes:

```bash
# in the React app
npm ci && npm run build            # -> dist/ with content-hashed assets

# in the deploy pipeline
bash scripts/seal-dist.sh          # version.json, checksums, SBOM, secrets scan
bash scripts/render-config.sh staging
```

Only `config.json` and the edge configuration differ per environment; a rebuild
per environment is an anti-pattern (`PLAYBOOK_DEVOPS_FRONTEND.md` section 3.3).
The playbook kit wires both halves with `devops-frontend/scripts/deploy-frontend.sh`.

## Siblings

Beautiful DevOps Frontend is part of the Beautiful series for the facta playbooks, the
21 implementations of [ai-coding-playbook](https://github.com/Facta-Dev/ai-coding-playbook):
[beautiful-android](https://github.com/Facta-Dev/beautiful-android),
[beautiful-cli](https://github.com/Facta-Dev/beautiful-cli),
[beautiful-cli-rust](https://github.com/Facta-Dev/beautiful-cli-rust),
[beautiful-desktop-gpui](https://github.com/Facta-Dev/beautiful-desktop-gpui),
[beautiful-devops](https://github.com/Facta-Dev/beautiful-devops),
[beautiful-devops-cli](https://github.com/Facta-Dev/beautiful-devops-cli),
[beautiful-devops-extension](https://github.com/Facta-Dev/beautiful-devops-extension),
[beautiful-devops-mobile](https://github.com/Facta-Dev/beautiful-devops-mobile),
[beautiful-electron](https://github.com/Facta-Dev/beautiful-electron),
[beautiful-extension](https://github.com/Facta-Dev/beautiful-extension),
[beautiful-go](https://github.com/Facta-Dev/beautiful-go),
[beautiful-ios](https://github.com/Facta-Dev/beautiful-ios),
[beautiful-j2ee](https://github.com/Facta-Dev/beautiful-j2ee),
[beautiful-mcp](https://github.com/Facta-Dev/beautiful-mcp),
[beautiful-nodejs](https://github.com/Facta-Dev/beautiful-nodejs),
[beautiful-python](https://github.com/Facta-Dev/beautiful-python),
[beautiful-qt](https://github.com/Facta-Dev/beautiful-qt),
[beautiful-react](https://github.com/Facta-Dev/beautiful-react),
[beautiful-react-native](https://github.com/Facta-Dev/beautiful-react-native),
[beautiful-rust](https://github.com/Facta-Dev/beautiful-rust).

The playbook is the normative 1 in the 1:n series; this repository is one of the
21 implementations, and every sibling ships the same three-skill shape.

`beautiful-devops` is the platform and infrastructure sibling; this pack is its frontend-deployment counterpart.

## Sources and attribution

Everything here is a restatement of
[`PLAYBOOK_DEVOPS_FRONTEND.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_FRONTEND.md)
and the shared contracts it depends on. Dated host claims carry the
playbook's `(verify)` marks: verify a provider's capability at adoption
rather than from memory.

## Architecture diagrams

Architecture diagrams are generated with [Archify](https://github.com/tt-a1i/archify)
into `docs/architecture/` as standalone HTML plus the typed JSON source and an SVG
export - never hand-drawn:

```bash
npx -y skills add tt-a1i/archify --skill archify --agent claude-code --global --copy --yes
```

<p align="center">
  <img src="docs/architecture/c4-containers.svg" alt="C4 container diagram of beautiful-devops-frontend: the agent runtime running the three devops-frontend skills, the lint policy engine and its fixture matrix, the CI gates that prove the rules fire, and the deploy surface they hold to the hosting edge under the playbook that governs them" width="900">
</p>

| Diagram | SVG | What it shows |
| --- | --- | --- |
| [c4-containers](docs/architecture/c4-containers.html) | [svg](docs/architecture/c4-containers.svg) | Container view: the agent runtime, the three devops-frontend skills and the lint policy engine with its fixture matrix on the kit side, gated by CI and pointed at the playbook they implement |
| [services-slices](docs/architecture/services-slices.architecture.html) | [svg](docs/architecture/services-slices.architecture.svg) | Module topology of the pack: `skills/`, `lints/` (engine and fixtures), `scripts/`, `tests/`, `.claude/`, `playbooks/` and the `plugin.json` distribution, with the gates as the walls between them |
| [auth-algorithm](docs/architecture/auth-algorithm.workflow.html) | [svg](docs/architecture/auth-algorithm.workflow.svg) | The trust algorithm, adapted from an auth flow: build, scan `dist/` for secrets, parse config strictly, ship a locked-down CSP and headers, treat the browser as untrusted and prefer OIDC to a long-lived token - and reject the artifact when a gate fails |
| [outbox-algorithm](docs/architecture/outbox-algorithm.workflow.html) | [svg](docs/architecture/outbox-algorithm.workflow.svg) | The release path, adapted from a transactional outbox: build once, seal, upload the new version without going live, smoke its own URL, then the atomic switch - with a rollback that re-points the alias to the previous version |
| [auth-sequence](docs/architecture/auth-sequence.sequence.html) | [svg](docs/architecture/auth-sequence.sequence.svg) | One change in time: CI ships a federated OIDC credential, the policy engine checks `dist/`, the artifact is sealed and signed, and the edge serves it through a strict CSP to the untrusted browser |
| [outbox-sequence](docs/architecture/outbox-sequence.sequence.html) | [svg](docs/architecture/outbox-sequence.sequence.svg) | The release in time: upload without going live, the smoke test on the version URL, the gradual rollout, and the alias re-point at the edge while browser tabs poll `version.json` |
| [database-dataflow](docs/architecture/database-dataflow.dataflow.html) | [svg](docs/architecture/database-dataflow.dataflow.svg) | Where the bytes go: `dist/` through the seal step into the release pipeline and the CDN or edge, with `config.json` as the one per-environment input and the browser at the end untrusted |
| [runtime-lifecycle](docs/architecture/runtime-lifecycle.lifecycle.html) | [svg](docs/architecture/runtime-lifecycle.lifecycle.svg) | The states of a release: build once, seal and sign, upload and smoke, then a gradual rollout that ends live, rolled back or retired, with the re-point as the way back to a healthy version |

The full per-diagram table with the JSON sources is in
[`docs/architecture/README.md`](docs/architecture/README.md). Regenerate the set after a
structural change; every component and edge cites file:line evidence; nothing under `docs/`
is imported by the build.

## License

MIT. See [LICENSE](LICENSE) and [PRIVACY.md](PRIVACY.md).
