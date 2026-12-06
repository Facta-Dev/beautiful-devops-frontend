---
name: devops-frontend-port
description: >-
  Port an existing web frontend deploy into the build-once contract: one
  artifact for every environment, a runtime config.json instead of baked
  environment values, content-hashed immutable assets, correct cache
  headers, a strict CSP, per-PR previews with a TTL, console-managed CDN
  and DNS moved into IaC, long-lived deploy tokens replaced by OIDC, and a
  tested rollback. Use this skill whenever the user asks to adopt build-once,
  migrate hosting, add per-PR previews, replace baked environment values with
  a runtime config.json, fix mutable asset caching, move console-clicked
  CDN/DNS into IaC, or replace long-lived deploy tokens with OIDC - even if
  they do not say "port". Synthesized from the facta frontend deployment
  playbook.
---

# Porting a web frontend deploy

> Playbook set:
> [`PLAYBOOK_MASTER.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_MASTER.md),
> then
> [`PLAYBOOK_DEVOPS_FRONTEND.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_FRONTEND.md),
> which this skill restates. `§N` cites a section of
> `PLAYBOOK_DEVOPS_FRONTEND.md`. The contract the port moves towards is
> stated in the
> [`devops-frontend-best-practices`](../devops-frontend-best-practices/SKILL.md)
> skill; read it before planning a port.

Porting a frontend deploy is not a rewrite. It is the removal of one class
of defect - the one that comes from the same source producing different
bytes per environment - and the addition of a few properties the old setup
never had.

## 1. Inventory the source state first

Before changing anything, write down what the deploy does today. A port
without an inventory is a rewrite with extra steps.

Record, each with a file path or a console location:

1. **The build**: the command, the package manager, the Node version, and
   whether the lockfile install is frozen (§3.2).
2. **The environments**: every environment that gets its own build. For
   each, the values that differ: the API base URL, the realtime URL, the
   tenant branding, the flags endpoint, the analytics or error-tracker
   identifiers, and any feature flags.
3. **Where those values are baked**: a `.env` file at build time, a webpack
   `DefinePlugin`, a `config/environments/*.json` import, a search-and-
   replace in the CI script. Name the file for each value.
4. **The hosting**: the provider, the bucket or the Worker, the DNS zone,
   the CDN and its cache rules, the TLS setup, the WAF rules, and which of
   them were clicked in a console rather than written in IaC (§4).
5. **The deploy credentials**: a long-lived API token stored as a CI
   secret, an SSH key, a service-account JSON key, or a person running a
   command from a laptop (§4.1, §16).
6. **The cache policy**: what is cached, for how long, and whether
   `index.html` and the assets share a policy (§5.1).
7. **The headers**: which security headers are set, where, and whether the
   CSP uses `unsafe-inline` or `unsafe-eval` (§6).
8. **The release process**: what a release does today, whether there is a
   version, whether the previous version is still reachable, and how a
   rollback is performed (§8.1).
9. **The previews**: whether a PR gets a URL, what backs it, and whether it
   expires (§7).
10. **The observability**: the error tracker, the RUM setup, the synthetics,
    and whether the source maps are public (§9).
11. **The secrets**: what is in the bundle today, and where each secret
    comes from (§3.2, §6).

Write the inventory into `PORTING.md` under "Source state". This is the
record of what the port found, and it is what the verification step is
checked against.

## 2. Port the behaviour before the convenience

The order matters. Porting the behaviour first means the port can be
verified against the old system at every step; porting the convenience first
means the two systems differ in more than one way and no test can tell which
change caused a difference.

Keep these identical until the port is done and verified:

- **The URLs the app serves.** The same routes, the same API paths, the same
  asset paths. A route that moves is a port that breaks users.
- **The cache lifetimes.** If the old setup cached the entrypoint for an
  hour, keep an hour until the new policy is proven, then move to
  `no-cache`. A sudden lifetime change looks like a cache bug in the wild.
- **The public identifiers.** The same OAuth client ID, the same Sentry DSN,
  the same map style URL. They are public, but they are also the tenant's
  identity in the provider's console; swapping them without asking creates
  a second orphaned project.
- **The public behaviour.** The same error states, the same redirects, the
  same login flow.

## 3. The moves, in order

Each move is one pull request, so it can be reviewed and reverted on its
own.

### 3.1 One artifact, configured at runtime (§3.1, §3.2)

- Build **once** in CI. The artifact is uploaded and promoted; nothing
  rebuilds it for another environment.
- Replace the baked values with a runtime `config.json`, generated at deploy
  time from the environment's configuration.
- Add `config.schema.json` and parse the config **strictly** at boot, so an
  invalid config fails fast with a friendly error screen instead of a
  half-configured app (App. G).
- Verify that the artifact's bytes are identical across environments. If
  they are not, something is still being baked: grep the built `dist/` for
  the old values.

### 3.2 Immutable assets and a correct cache policy (§5.1)

- Turn on content-hashed filenames. The entrypoint then references the
  hashed names.
- `/assets/*` becomes `public, max-age=31536000, immutable`.
- `/index.html`, `/config.json` and `/version.json` become `no-cache`.
- Add `version.json` with `version`, `commit`, `builtAt`, `assetsManifest`
  and `minApi`, and poll it in the app for the non-blocking refresh prompt
  (§5.2).

### 3.3 The edge configuration (§6)

- Set the security headers at the edge, not in the app: HSTS, `nosniff`,
  `Referrer-Policy`, `Permissions-Policy`.
- Replace a CSP with `unsafe-inline` or `unsafe-eval` with a nonce or a
  hash, and set `frame-ancestors 'none'` and `object-src 'none'`.
- Add `X-Robots-Tag: noindex` to the admin surfaces.
- Set CORS on the API with explicit origins, and remove the wildcard at the
  edge.

### 3.4 The release path (§8.1, §8.3)

- Upload the artifact as a **version** that is not live, smoke that
  version's own URL, then roll out gradually.
- Gate the rollout on RUM, the JS error rate and the chunk-load failure
  rate; a stale metric halts it.
- Write `ROLLBACK.md`: re-point the alias to the previous version, purge
  only the entrypoints, verify the synthetics and the RUM recovery, keep the
  bad version for forensics, write the incident note (App. H).
- **Drill the rollback** before the first production release. A rollback
  path that was never executed is a hypothesis.

### 3.5 Previews (§7)

- Give each PR a preview URL with a TTL and auto-delete, synthetic data and
  a test IdP.
- Run the smoke, a11y, visual and Lighthouse checks on the preview.
- Point the preview at a preview API namespace, never at production.

### 3.6 Infrastructure as code (§4)

- Move the console-created bucket, CDN distribution, DNS records, WAF rules
  and TLS certificates into IaC.
- Import the existing resources rather than recreating them, so the port
  does not cut over by accident.
- The deploy becomes `plan` -> `review` -> `apply` from the pipeline, never
  a laptop.

### 3.7 Credentials (§4.1, §1 D10)

- Replace the long-lived API token with an OIDC federation to the host,
  scoped to the single Worker, zone, bucket prefix or distribution.
- Delete the old token once the OIDC role works, and check where it was
  used.

### 3.8 The artifact's provenance (§3.2, §14)

- Produce `checksums.sha256` over every file in `dist/` and an
  `sbom.cdx.json`.
- Sign the artifact (`cosign sign-blob`) and verify it before publishing.
- Seal the evidence bundle: the checksums, the SBOM, the provenance, the
  test, a11y, visual and Lighthouse reports, the CSP report summary, the
  third-party inventory, the approvals and the rollout log.

### 3.9 Prove the port with the engine (§3.2, §5.1, §6)

The pack's policy engine reads the deploy tree. Run it over the source tree
before the moves and over the ported tree after them:

```bash
python3 lints/engine.py <source-tree>     # findings expected: the port has work to do
python3 lints/engine.py <ported-tree>     # no findings
```

Each rule that fires on the source must be silent on the ported tree. The
engine cannot see whether the CI job deploys from `main`, whether the preview
points at production, or whether the API authorizes the client, so those stay
on the human checklist - but the mechanical rules are proven, not asserted,
and PORTING.md records the two runs.

## 4. PORTING.md

The port ends with a file that answers five questions. Keep the structure.

```markdown
# PORTING.md — <app> frontend deploy

## Source state
What the deploy did before the port: the build, the environments and the
values that differed, where those values were baked, the hosting, the
credentials, the cache policy, the headers, the release process, the
previews, the observability, the secrets. One line per item, with the file
path or the console location.

## What changed
Each move as its own entry: what moved, the pull request or the commit, the
playbook section it satisfies (§N), and how it was verified.

## What did not change
Everything deliberately left alone, and why: the URLs, the cache lifetimes
during the transition, the public identifiers, the public behaviour, the
deferred moves with their reason and their trigger.

## Verification
How the port was verified, with the evidence: the byte-identical artifact
across environments, the boot with an invalid config, the cache headers
observed at the edge, the CSP with no violations on the critical flows, the
preview with its TTL, the OIDC deploy, the drill of the rollback, the engine
run (N rules fired on the source tree, 0 on the ported tree), and the four
local gates green.

## Known gaps
What is still open, what it risks, and who owns it. An empty section here
is a claim; list the gaps.
```

## 5. No permanent parallel stack

Two stacks running side by side is a migration with no end. Give the port a
date and a condition: the old deploy is decommissioned when the new one has
served a full release train with the gates green and the rollback drilled.

If the old stack has to stay for a while, say why in "Known gaps", name the
date it goes away, and make sure it is read-only from then on - a stack that
still receives deploys will drift back into being the source of truth.

## 6. What the port must not do

- **No behaviour change.** A port that changes what the app does is a
  feature release wearing a port's clothes. Ship it separately.
- **No secrets in the bundle.** If the old build baked an API key, the port
  replaces it with a runtime config value and a server-side call.
- **No hand-edited console state** left behind. IaC owns it, or the port
  did not finish.
- **No skipped verification.** Every entry in "What changed" names how it
  was verified. An entry without evidence is a hope.
