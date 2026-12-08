---
name: devops-frontend-review
description: >-
  Review a web frontend deploy: the dist/ layout, the asset naming, the
  runtime config.json and its schema, the _headers / firebase.json /
  wrangler.jsonc / nginx.conf edge configuration, the CSP and the security
  headers, the cache policy, the CI deploy workflow, the bundle budgets, the
  artifact's checksums and signature, the preview setup, and the rollback
  runbook. Use this skill whenever the user asks to review, audit or check a
  frontend deploy, a dist/ tree, an edge configuration, a CSP, a cache
  policy, a deploy pipeline or a rollback runbook, or asks whether their web
  release is shippable - even if they do not say "review". Synthesized from
  the facta frontend deployment playbook.
---

# Reviewing a web frontend deploy

> Playbook set:
> [`PLAYBOOK_MASTER.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_MASTER.md),
> then
> [`PLAYBOOK_DEVOPS_FRONTEND.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_FRONTEND.md),
> which this skill restates. `§N` cites a section of
> `PLAYBOOK_DEVOPS_FRONTEND.md`. The contract is stated in the
> [`devops-frontend-best-practices`](../devops-frontend-best-practices/SKILL.md)
> skill, whose reference digests carry the checklist this review enforces.

A review of a frontend deploy answers one question: **would this release
hurt anyone?** It is not a style pass, and it is not a list of preferences.

## Deterministic pre-pass (Open Code Review)

Before walking the checklist, let `ocr` decide *what* to review and seed the
rule set:

1. `ocr delegate preview --format json` lists the reviewable files, the
   excluded files and the reason; review every reviewable file.
2. `ocr delegate rule --format json <path...>` returns the base rule group per
   language; treat it as the minimum bar under this skill's categories.
3. For a deeper pass, `ocr review --audience agent --format json --model <tier>`
   runs OCR's native pipeline over the same diff; fold its critical/high
   findings into the verdict.

Delegation is LLM-free. Native review reuses the Claude Code endpoint when
`ANTHROPIC_BASE_URL` and `ANTHROPIC_AUTH_TOKEN` are set, and takes the model
from `--model`. If `ocr` is not on `PATH`, note it and continue with the
checklist. A critical/high finding from either mode is a BLOCK.

## 1. Decide the scope

Before reading anything, state what is in scope and what is not. A deploy
spans the application, the build, the host, the edge and the pipeline, and
a review that reads all of it shallowly finds less than one that reads the
deploy surface deeply.

Usually in scope: the `dist/` layout, the build configuration, the edge
configuration, the deploy workflow, the budget configuration, the artifact
provenance, the preview setup and the rollback runbook.

Usually out of scope unless asked: the application code, the API contract
beyond the client's usage of it, and the backend deploys.

Say which you chose and why, in one line.

## 2. The priority order

Findings are ranked by the damage they cause, not by how easy they are to
fix. The order is fixed:

1. **Secrets and data exposure.** A secret in the bundle, a public bucket
   without OAC, a wildcard CORS at the edge, an indexable admin page, an
   authenticated page cached publicly. These are immediate compromises
   (§6, §16).
2. **Cache and version skew, and a missing rollback.** A long-cached
   `index.html`, mutable hashed assets, old assets deleted at release, an
   SPA fallback that swallows a missing asset. These are the failures that
   reach every user at once (§5, §16).
3. **CSP and header gaps.** A missing HSTS, a CSP with `unsafe-inline`, a
   missing `X-Robots-Tag` on the admin surface (§6).
4. **Build and release hygiene.** A per-environment rebuild, a baked
   environment value, an unvalidated runtime config, a missing bundle budget,
   an unsigned artifact (§3.2, §10, §14).
5. **Observability and cost.** No RUM, no error tracking, no synthetics, no
   preview TTL, no cache-hit or egress tracking (§7, §9, §13).

Within one priority, rank by blast radius: a rule broken on every request
outranks a rule broken on one route.

## 3. What to check per surface

### The artifact (`dist/`)

- Do the names under `assets/` carry a content hash? Does `index.html`
  reference the hashed names? (§3.1, §3.2)
- Does `config.json` carry `apiBaseUrl` and `build.version` /
  `build.commit`, and does it carry anything secret? (§3.2, §6)
- Is there a `version.json`, and does it carry `version`, `commit` and
  `minApi`? (§5.2)
- Is `checksums.sha256` present, and does it cover every file in `dist/`?
  Is there an `sbom.cdx.json`? (§3.2, §14)
- Are the source maps deployed publicly? (§3.2)
- Is there a public source map or a `.map` file reachable from the edge?
  (§3.2)

### The build

- Is the install frozen, with a pinned Node and package manager? (§3.2)
- Are the bundle budgets declared, and does CI run the check as a failing
  step? (§3.2, §10)
- Are the Web Vitals thresholds declared? (§10)
- Is the app built once, or once per environment? (§3.1)

### The edge configuration

- `/assets/*` cached `public, max-age=31536000, immutable`; the entrypoints
  `no-cache`? (§5.1)
- HSTS with the right minimum, `nosniff`, `Referrer-Policy`,
  `Permissions-Policy`? (§6)
- A CSP with `frame-ancestors 'none'` and `object-src 'none'`, and no
  `unsafe-inline` or `unsafe-eval`? (§6)
- `X-Robots-Tag: noindex` on the admin surfaces? (§6)
- Does the SPA fallback swallow a missing asset or an API path? (§4.1)
- Is CORS a wildcard at the edge rather than on the API? (§6)

### The release

- Is the artifact uploaded as a version that is not live, and is that
  version's own URL smoked? (§8.1)
- Is the rollout gradual, and gated on RUM, the error rate and the
  chunk-load failure rate? (§8.1, §8.3)
- Does a stale metric halt the rollout? (§8.3)
- Are the previous releases retained, and does the purge touch the
  entrypoints only? (§5.2, §5.3)
- Is the artifact signed and verified before publishing? (§3.2)
- Does the deploy use OIDC, and is production a protected environment?
  (§4.1)
- Is there a `ROLLBACK.md` that states the re-point, the verification and
  the incident note? (§8.1, App. H)

### The previews

- Does every PR get a preview URL, with synthetic data, a TTL and
  auto-delete? (§7)
- Do the smoke, a11y, visual and Lighthouse checks run on the preview? (§7)
- Could the preview reach a production API or production data? (§7)

### The observability

- Is there RUM on the Core Web Vitals, with release and route dimensions?
  (§9)
- Is there an error tracker, and are the source maps private? (§9)
- Are there synthetics on the critical journeys? (§9)

## 4. The procedure

1. **Run the engine first.** If the pack's policy engine is available, run
   it over the deploy tree:

   ```bash
   python3 lints/engine.py path/to/the-deploy-tree
   ```

   It checks nine rules and reports a file and a line for each finding. Its
   findings are the starting list, not the review.
2. **Read the parts the engine cannot see.** The engine reads the deploy
   tree; it does not know whether the CI job deploys from `main`, whether
   the preview points at production, whether the API authorizes the client,
   or whether the artifact that was smoked is the artifact that was
   published.
3. **Trace one release end to end.** From the merge commit to the live
   bytes: the build, the seal, the upload, the smoke, the rollout, the
   gates, the switch, the evidence. A gap anywhere in that chain is a
   finding, and it is usually the one the file-by-file reading missed.
4. **Check what the old shell does.** Ask what happens to a user whose tab
   was open before the release: does their lazy chunk still resolve? Does
   the version poll find the new release? (§5.2)
5. **Say what the deploy already does well.** A review that lists only
   problems is a partial report; the deploy's existing strengths are part
   of what the reader needs.

## 5. The report format

Rank the findings. For each one:

- **The file and the line** (`path/to/file:42`), or the console location for
  something that is not in a file.
- **What is wrong**, in one sentence.
- **The playbook section it breaks** (`§6`, `§5.1`), so the reader can check
  the rule rather than take the reviewer's word.
- **The smallest fix**, concrete enough to apply. "Add
  `Strict-Transport-Security: max-age=31536000; includeSubDomains` to the
  `/*` block of `_headers`" is a fix; "improve the security posture" is
  not.

Group them under four headings, in this order:

```markdown
## Must fix
Findings that break the contract and would cause harm in production.

## Should fix
Findings that break the contract but with a narrower blast radius, or that
leave the deploy fragile.

## Consider
Findings that are not contract violations: a real improvement with a real
cost, or a question the reader should decide.

## What it already does well
The parts of the deploy that already satisfy the contract. Name them
specifically, so the reader knows what not to touch.
```

Rules for the report:

- **Cite, do not edit.** A review reports; it does not change the deploy.
  Offer to apply the fixes.
- **Every finding carries a section.** A finding without a playbook section
  is an opinion.
- **No finding without a line.** If the problem is the absence of
  something, cite the place it should be (the file that should hold it, or
  the step that should exist in the workflow).
- **The rank is the argument.** If the reader disagrees with the order,
  they can disagree with the reasoning; that is the point of stating it.

[`examples/review-web-deploy.md`](../../examples/review-web-deploy.md) is the
**canonical report shape**: mirror its section order (Verdict, Must fix,
Should fix, Consider, What it already does well) and its finding anatomy -
a heading with `file:line` and the playbook sections, the quoted snippet,
the consequence and the smallest fix.

## 6. The anti-pattern cheat sheet (§16)

Reject these in review. Each is a row of the anti-pattern table, and each
one is a finding on sight:

- Rebuilding the bundle per environment, or baking environment values.
- Caching `index.html` for a long time; mutating hashed assets.
- Deleting the old assets immediately after a release.
- An SPA fallback that returns 200 for missing assets and API paths.
- Public S3 or GCS buckets; website endpoints without OAC or auth.
- Secrets, API keys or private tokens in the bundle or the edge config.
- A weak or absent CSP; `unsafe-inline` or `unsafe-eval` as a crutch.
- Production deploys from a laptop, or with long-lived tokens.
- Previews against production data or APIs; previews without a TTL.
- A frontend "contract" release that breaks older clients.
- A service worker without an update or kill strategy.
- Indexable admin pages, or pages cached publicly with user data.
- Third-party scripts without SRI and review.

## 7. The five playbook skills, covered here

The playbook names five skills in §15: `new-web-deploy`, `csp-review`,
`cache-policy-check`, `release-readiness-web` and `rum-regression-analysis`.
This pack covers all five by section rather than shipping five skills:

| Playbook skill | Covered by |
|---|---|
| `new-web-deploy` | the best-practices skill (§3-§8) and the port skill |
| `csp-review` | the best-practices skill's security digest (§6) and the review skill's edge checks |
| `cache-policy-check` | the best-practices skill's caching digest (§5) and the review skill's edge checks |
| `release-readiness-web` | the best-practices skill's release digest (§8, §14, §17) and the review skill's release checks |
| `rum-regression-analysis` | the best-practices skill's observability digest (§8.3, §9, §10) and the review skill's observability checks |
