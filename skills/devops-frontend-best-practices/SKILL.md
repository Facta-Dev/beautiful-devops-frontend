---
name: devops-frontend-best-practices
description: >-
  Build and release a web frontend deploy: build once and configure at
  runtime, content-hashed immutable assets with a tiny revalidated
  entrypoint, atomic versioned releases with instant rollback, a strict CSP
  and the security headers at the edge, previews per pull request, real-user
  measurement (Core Web Vitals, JS errors, chunk-load failures), bundle
  budgets enforced in CI, a signed and checksummed artifact, and OIDC deploys
  with no long-lived credentials. Use this skill whenever you add or change a
  frontend build, a hosting recipe (Cloudflare Workers static assets,
  S3+CloudFront, Firebase Hosting, Azure Static Web Apps, Netlify/Vercel,
  self-hosted Nginx), a _headers / firebase.json / wrangler.jsonc / nginx.conf
  file, a CI deploy workflow, a preview environment, a rollback runbook, or a
  bundle budget - or when someone asks whether a web deploy is
  production-ready. Synthesized from the facta frontend deployment playbook.
---

# Frontend deployment best practices

> Playbook set: start with
> [`PLAYBOOK_MASTER.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_MASTER.md) -
> the catalog, precedence and cross-playbook invariants - then
> [`PLAYBOOK_DEVOPS_FRONTEND.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_FRONTEND.md),
> which this skill restates. The shared contracts are
> [`PLAYBOOK_FRONTEND.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_FRONTEND.md)
> (the app itself), `PLAYBOOK_SECURITY.md` (headers and supply chain),
> `PLAYBOOK_TESTS.md` and `PLAYBOOK_URLS.md`. `§N` cites a section of
> `PLAYBOOK_DEVOPS_FRONTEND.md`. Dated claims the playbook marks carry that
> mark: host capabilities and CLI syntax are verified at adoption, not
> memorized.

This skill teaches the contract a web deploy must satisfy before real users
get it. Deeper digests live in `references/`:

- [`hosting-and-edge.md`](references/hosting-and-edge.md) - the portable
  contract, the host selection matrix, and the per-host recipes (§4, App. A/C/D/E).
- [`caching-and-version-skew.md`](references/caching-and-version-skew.md) - the
  cache policy per path, retention, version polling and purging (§5, App. B).
- [`security-headers-and-csp.md`](references/security-headers-and-csp.md) - the
  header table, third-party scripts, CORS, WAF and the CSP diff technique (§6).
- [`release-rollout-and-observability.md`](references/release-rollout-and-observability.md) -
  the release flow, rollout strategies, health gates, observability and the
  evidence bundle (§8-§14, App. F/H).
- [`review-checklist.md`](references/review-checklist.md) - the DoD, the
  per-release checklist and the anti-pattern table (§16, §17).

## 1. The nine rules that carry the contract

1. **Build once; configure at runtime** (§1 D1/D3/D4, §3.2). One artifact for
   every environment. The environment's differences arrive in a runtime
   `config.json` that carries no secrets, and in edge configuration. Never
   rebuild per environment and never bake an environment value into the
   bundle.
2. **Immutable, content-hashed assets and a tiny mutable entrypoint** (§3.1,
   §3.2, §5.1). Assets carry a hash in their name and are cached
   `public, max-age=31536000, immutable`. `index.html`, `config.json` and
   `version.json` are `no-cache` and revalidated. A new build produces new
   names, never mutated bytes.
3. **Atomic releases and instant rollback** (§3.1, §8.1). A release is a
   versioned set of files. Going live and rolling back are re-pointing an
   alias, not mutating files in place. The previous releases stay reachable.
4. **The browser is untrusted and public** (§3.2, §6). No secrets in the
   bundle, only public identifiers. The backend authorizes everything;
   `{userType}` never authorizes. A strict CSP and the security headers are
   set at the edge.
5. **Frontend and backend deploy independently, under a compatibility
   contract** (§1 D1, §5.2, §8.4). Backend expands first, frontend second,
   backend contracts last. Clients tolerate version skew.
6. **Every PR gets a preview** (§1 D7, §7). A preview URL, synthetic data, a
   TTL with auto-delete, automated smoke, a11y, visual and Lighthouse checks,
   and never a preview pointed at production data.
7. **Measure real users** (§1 D9, §8.3, §9, §10). RUM on Core Web Vitals,
   JS error rate, chunk-load failure rate; the rollout is gated on those
   numbers and stale metrics halt it.
8. **No long-lived credentials** (§1 D10, §4.1). CI federates over OIDC to the
   host. Production deploys run in a protected environment.
9. **Portable by design** (§1 D12, §4). No host-specific feature in
   application code; host features live in deploy configuration.

## 2. The artifact (§3.1, §3.2)

```text
dist/
├── index.html                    # entrypoint (no-cache); references hashed assets
├── assets/                       # content-hashed JS/CSS/fonts/images (immutable)
├── config.json                   # runtime config for the environment (generated at deploy)
├── version.json                  # { version, commit, builtAt, assetsManifest, minApi }
├── _headers / _redirects         # host-portable rules where supported
├── robots.txt  security.txt  .well-known/...
└── sbom.cdx.json  checksums.sha256
```

- **Frozen installs**: pinned Node and package manager, `--frozen-lockfile`,
  `--ignore-scripts`, no network at build beyond the registry proxy.
- **Content-hashed filenames**; code-split per route and per `{userType}`
  shell; bundle budgets enforced, and the build fails on a regression.
- **No secrets in the bundle**: only public identifiers (OAuth client IDs,
  Sentry DSN-class public keys, map style URLs). A secrets scan runs on
  `dist/`.
- **Source maps** are generated, uploaded privately to the error tracker with
  the release name, and not deployed publicly.
- **Environment injection**: `config.json` is produced from the environment's
  config at deploy time and validated against a schema; the app refuses to
  boot on invalid config and shows a clear error state.
- **Artifacts are signed and attested**: `cosign sign-blob`, a provenance
  attestation, `checksums.sha256`; the deploy job verifies them before
  publishing.
- **Release name** = `<app>@<semver>+<shortsha>`, embedded in `version.json`,
  the error tracker, RUM and the response headers.

The artifact is produced by the application build (the frontend contract,
`beautiful-react` or `frontend/`), not by this contract. Build the app once
(`dist/` with hashed assets), then seal and configure **that** tree; a build
step that reads an environment variable is a finding (`PLAYBOOK_DEVOPS_FRONTEND.md`
section 3.3).

## 3. The runtime config (§3.2, App. G)

```ts
// boot.ts - build once, configure at runtime
const raw = await fetch('/config.json', { cache: 'no-store' }).then(r => r.json());
const config = ConfigSchema.strict().parse(raw);   // fail fast on invalid config
const sdk = createSdk({ baseUrl: config.apiBaseUrl, clientInfo: `web/${config.build.version}` });
```

The config carries `apiBaseUrl`, `realtimeUrl`, `tenantBranding`, `flagsUrl`,
`sentryPublicDsn` and `build: { version, commit }`. No secrets. The schema is
strict: an unknown or missing key fails the boot with a friendly error
screen rather than a half-configured app.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["apiBaseUrl", "build"],
  "additionalProperties": false,
  "properties": {
    "apiBaseUrl": { "type": "string", "format": "uri" },
    "realtimeUrl": { "type": "string" },
    "tenantBranding": { "type": "object" },
    "flagsUrl": { "type": "string" },
    "sentryPublicDsn": { "type": "string" },
    "build": {
      "type": "object",
      "required": ["version", "commit"],
      "properties": {
        "version": { "type": "string" },
        "commit": { "type": "string" }
      }
    }
  }
}
```

## 4. Caching, versioning and skew (§5)

| Path | `Cache-Control` |
|---|---|
| `/assets/*` (hashed) | `public, max-age=31536000, immutable` |
| `/index.html`, `/config.json`, `/version.json` | `no-cache` + `ETag` |
| `/.well-known/*`, `robots.txt` | short TTL (about 1 h) |
| HTML for authenticated SSR pages | `private, no-store` |

- **Retain** the assets of the previous N releases (14 days or N=5) so a tab
  left open on an old shell can still load its lazy chunks; clean up after
  that with a lifecycle rule.
- The app **polls `/version.json`** on focus and shows a non-blocking "new
  version available - refresh" prompt; `minApi` can force a refresh.
- **Chunk-load recovery**: on a dynamic import failure, reload once (guarded
  against a loop) and report it to RUM.
- **Purge only the entrypoints** on a release. No wildcard purges.
- **Service workers** are off by default. If used: narrow scope, versioned
  with the release, never cache an authenticated API response, an unregister
  kill switch, and a tested update flow.

## 5. Security headers and edge configuration (§6)

| Control | Standard |
|---|---|
| CSP | `default-src 'self'; script-src 'self' [nonce/hash]; ...; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'`, with `report-to` |
| HSTS | `max-age=31536000; includeSubDomains`; preload only after every subdomain is HTTPS |
| Other | `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, minimal `Permissions-Policy`; COOP/CORP/COEP only when cross-origin isolation is required |
| Third-party scripts | avoid; otherwise SRI, pinned version, CSP allowlist, privacy review |
| CORS | on the API with explicit origins, never a wildcard at the edge |
| Indexing | `/admin/*`, `/partner/*`, `/app/*` carry `X-Robots-Tag: noindex` |

`unsafe-inline` and `unsafe-eval` are a crutch, not a policy. The CSP is
tested in e2e (no violations on the critical flows) and a header or CSP change
goes through the security fan-out review.

## 6. Environments and previews (§7)

| Environment | Backend | Data | Access |
|---|---|---|---|
| Preview (per PR) | preview API namespace | synthetic | protected, `noindex` |
| Staging | staging API | synthetic prod-shaped | SSO |
| Production | production API | real | public per product |

Preview rules: a TTL with auto-delete on merge or close, a `config.json`
generated for the preview's API URL, a test IdP and tenant, a PR comment with
the URL and the check results, automated smoke, axe a11y, visual regression
and Lighthouse CI on the preview. Never point a preview at a production API
or production data.

## 7. Release and rollout (§8)

```text
PR merge -> build once -> sign/attest/SBOM -> staging (config.json for staging)
-> e2e, a11y, perf, visual -> release tag -> approval -> upload version V (not live)
-> smoke on V's preview URL -> gradual/canary -> health gates -> 100% -> seal evidence
Rollback: re-point the alias to the previous version (seconds) -> verify -> incident note
```

- **Strategies** (§8.2): atomic switch (default), percentage canary,
  header/cookie canary, per-tenant allowlist, feature flags with an owner and
  an expiry.
- **Health gates** (§8.3): RUM LCP/INP/CLS p75 against the baseline, JS error
  rate per release, chunk-load failure rate, unhandled rejections, API errors
  attributed to the release, critical-journey success, synthetics from
  several regions. Stale or missing metrics halt the rollout. Bake times per
  step (5% -> 25% -> 50% -> 100%, 10-30 minutes each).
- **Compatibility ordering** (§8.4): backend expand -> frontend -> backend
  contract, and only once the old frontend versions fall below the support
  threshold.
- **Maintenance and incident modes** (§8.5): a maintenance page, a
  read-only banner, kill switches, a status page link in the shell, incident
  runbooks.

## 8. Observability and performance gates (§9, §10)

- **RUM** on `web-vitals` (LCP, INP, CLS, TTFB) with release, route,
  device-class and country dimensions; sampling and consent-aware.
- **Errors** in an error tracker with private source maps per release,
  breadcrumbs without PII, and a correlation id from API errors.
- **Synthetics** on the critical journeys per region; **CDN/edge** signals:
  cache hit ratio, 4xx/5xx by path, WAF blocks, origin latency and egress.
- **Performance gates**: app-shell JS per route ≤ 200 KB gzip (calibrate),
  LCP ≤ 2.5 s, INP ≤ 200 ms, CLS ≤ 0.1 at p75; a Lighthouse CI budget that
  fails the PR; an allowlist for third-party scripts.

## 9. Release evidence (§14)

Each web release seals: artifact checksums, the SBOM, the provenance
attestation, the test, a11y, visual and Lighthouse reports, a CSP report
summary, the third-party inventory, the accessibility statement, the
approvals and the rollout log.

## 10. Definition of done (§17)

A new frontend deployment is done when: the artifact is built once with
hashed assets, `version.json`, SBOM, checksums and a signature; the runtime
`config.json` is schema-validated and the secrets scan is green; the host
recipe is IaC with the SPA fallback, the headers, the cache policy,
compression and HTTP/2+; the release layout has an atomic switch, retained
previous versions and a tested rollback; every PR has a preview with a TTL
and the automated checks; the CSP and the security headers are reviewed and
the report endpoint is monitored; RUM, error tracking with private source
maps and synthetics are in place with release markers; the version-skew
policy is implemented; and the deploy role is OIDC and scoped, with
production protected.

## 11. Worked example

[`examples/review-web-deploy.md`](../../examples/review-web-deploy.md) is a
full worked review of a plausible flawed frontend deploy tree - a Vite
bundle, a `_headers` file and a CI deploy workflow - produced with the
[`devops-frontend-review`](../devops-frontend-review/SKILL.md) skill. It
shows the report shape and the ranking; the blocks it quotes are
deliberately non-compliant.
