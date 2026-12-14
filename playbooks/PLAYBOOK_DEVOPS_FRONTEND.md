---
id: DEVOPS_FRONTEND
version: 1.0.0
status: active
last_reviewed: 2026-11-19
review_cadence_days: 60
owner: frontend + platform
depends_on: [MASTER, DEVOPS_INFRA, FRONTEND, URLS, SECURITY, TESTS, AUDIT]
---

# PLAYBOOK_DEVOPS_FRONTEND.md — Deploying web frontends (static first): Cloudflare, AWS, GCP, Azure and self-hosted

How every Heimdall **web frontend** (React SPA, optionally SSR/edge-rendered
apps, documentation sites) is built, packaged, hosted, secured, previewed,
rolled out and rolled back. The default is **a static bundle served from a global
edge/CDN**, deployable to **Cloudflare (Workers static assets), AWS (S3 +
CloudFront), GCP (Firebase Hosting / Cloud Storage + CDN / Cloud Run), Azure
Static Web Apps, Netlify/Vercel, or your own Nginx on Kubernetes**; this file
defines one portable contract and the per-host recipe.

It specializes `PLAYBOOK_DEVOPS_INFRA.md` (build once, sign, promote, progressive delivery,
evidence) and relies on `PLAYBOOK_DEVOPS_INFRA.md` (DNS, edge, WAF, IaC) and
`PLAYBOOK_BACKEND.md` (self-hosted option, API compatibility). Application
requirements come from `PLAYBOOK_FRONTEND.md` (MVVM + SDK, guards, route grammar),
`PLAYBOOK_FRONTEND.md` (performance, accessibility, i18n budgets), `PLAYBOOK_URLS.md`
(`/app`, `/admin`, `/public` experiences) and `PLAYBOOK_SECURITY.md` §6, §9, §11
(headers, CSP, supply chain).

The rules that carry the whole file:

1. **Build once; configure at runtime.** One artifact for all environments; environment
   differences come from a runtime `config.json` (no secrets) and edge configuration.
2. **Immutable, content-hashed assets + a tiny mutable entrypoint.** Assets are cached for a
   year; `index.html` and `config.json` are revalidated; old assets are retained so users on an
   old shell never hit missing chunks.
3. **Atomic releases and instant rollback.** A release is a versioned set of files; going live
   or rolling back is re-pointing an alias, never mutating files in place.
4. **The browser is untrusted and public.** No secrets in bundles; strict CSP and security
   headers at the edge; the backend authorizes everything; `{userType}` never authorizes.
5. **Frontend and backend deploy independently** under a compatibility contract: backend
   expand first, frontend second, backend contract last; clients tolerate version skew.
6. **Every PR gets a preview** with synthetic data, automated a11y/visual/perf checks and a
   TTL.
7. **Measure real users** (Core Web Vitals, JS errors, chunk-load failures) and gate
   rollouts on them.
8. **No long-lived credentials**: deploy via OIDC federation to the host; protected
   environments for production.
9. **Portable by design**: no host-specific features in application code; host features live in
   deploy configuration.

> Verification note (as of 2026-11-19). **Cloudflare recommends Workers static assets** for
> new projects (Pages remains supported with a migration guide) and offers preview URLs,
> versioned uploads and **gradual deployments**; Wrangler is on v4. AWS, GCP, Azure, Netlify and
> Vercel capabilities (CloudFront Functions/KeyValueStore, Firebase Hosting channels,
> Static Web Apps previews) evolve: re-verify at adoption. Web Vitals thresholds used here
> (LCP ≤ 2.5 s, INP ≤ 200 ms, CLS ≤ 0.1 at p75) follow Google's published guidance. Items
> marked **(verify)** depend on provider behavior or versions.

---

## 1. Decisions up front (record each as an ADR)

| # | Decision | Recommendation | Rationale / alternatives |
|---|---|---|---|
| D1 | Rendering model | **Static SPA** (Vite build) by default; **SSR/edge rendering** only for public SEO pages or measured LCP needs | Cheapest, fastest, most portable; auth'd app shells don't need SSR |
| D2 | Default host | **The cloud you already run** for governance simplicity; **Cloudflare Workers static assets** is the recommended global-edge default when no constraint exists | Section 4 matrix |
| D3 | Artifact | Immutable `dist/` + `version.json` + checksum manifest + SBOM + provenance, stored as a release artifact | `DEVOPS` §5 |
| D4 | Runtime config | `config.json` fetched at boot (non-secret: API base URL, tenant branding, flags endpoint, build info) | Build once |
| D5 | Caching | Hashed assets `immutable`, entrypoints revalidated; **retain previous N versions** | Section 5 |
| D6 | Release | Versioned directory/aliases with **atomic switch** and gradual/percentage or header-based canary where the host supports it | Section 8 |
| D7 | Previews | Per-PR preview URL + test API namespace + auto-expiry | Section 7 |
| D8 | Edge security | CSP (nonce/hash), HSTS, COOP/CORP as needed, Referrer-Policy, Permissions-Policy, WAF/bot rules | Section 6 |
| D9 | Observability | RUM (web-vitals), error tracking with private source maps, synthetic probes, CDN logs | Section 9 |
| D10 | Credentials | OIDC to the host; no stored deploy tokens where federation exists | `DEVOPS` §4 |
| D11 | Service workers | **Off by default**; if used (PWA/offline), versioned with a kill switch and update UX | Section 5.4 |
| D12 | Self-host option | Static bundle baked into a minimal **unprivileged Nginx** image — deployed on Kubernetes through the backend pipeline (Section 4.6), or on the single-host standard shape behind the Cloudflare Tunnel (`DEVOPS_INFRA` §2.1/D16, Appendix G) | Section 4.6 or `DEVOPS_INFRA` §2.1 |

---

## 2. Frontend deliverables

| Deliverable | Hosting class | Notes |
|---|---|---|
| **Web app** (`/app`, `/admin`, `/partner`) | Static SPA on edge/CDN; shells code-split per `{userType}` | Same bundle; authorization is server-side |
| **Public/marketing/pricing** (`/public`) | Static or SSR/SSG with SEO | Cache aggressively; privacy/consent banners |
| **Docs/help center** | Static site generator on the same edge | Versioned docs, search index built at release |
| **Embedded UIs** (Electron/extension/RN) | **Not hosted**: bundled into their packages | Delivered by their own DevOps playbooks |
| **Micro-frontends** | Avoid; by ADR only | Version skew and CSP complexity |
| **BI/embedded dashboards** | Third-party hosts with signed tenant-scoped embeds | `UI_UX` §10.4.1; CSP `frame-src` allowlist |

---

## 3. Build and artifact

### 3.1 Artifact layout

```text
dist/
├── index.html                    # entrypoint (no-cache); references hashed assets
├── assets/                       # content-hashed JS/CSS/fonts/images (immutable)
├── config.json                   # runtime config for the environment (generated at deploy, not baked)  [or config.template.json]
├── version.json                  # { "version", "commit", "builtAt", "assetsManifest", "minApi" }
├── _headers / _redirects         # host-portable rules where supported (Cloudflare/Netlify); other hosts use their native config
├── robots.txt  security.txt  .well-known/…
└── sbom.cdx.json  checksums.sha256
```

### 3.2 Build rules

* **Frozen dependency installs** (`--frozen-lockfile`, `--ignore-scripts`), pinned Node/pnpm, no network at build beyond the registry proxy; reproducible output where practical.
* **Content-hashed filenames**; code-split per route and per `{userType}` shell; bundle budgets enforced (`UI_UX` §14): fail the build on regression.
* **No secrets in the bundle**: only public identifiers (OAuth client IDs, Sentry DSN-class public keys, map style URLs); a secrets scan runs on `dist/`.
* **Source maps** are generated, **uploaded privately** to the error tracker with the release name, and **not deployed publicly** (or deployed behind auth only).
* **Environment injection**: `config.json` is produced from the environment's config (Git overlays) at deploy time and validated against a schema; the app refuses to boot on invalid config and shows a clear error state.
* **Artifacts are signed and attested**: `cosign sign-blob` (or the host's equivalent), provenance attestation, `checksums.sha256`; the deploy job verifies them before publishing.
* **Release name** = `<app>@<semver>+<shortsha>`; embedded in `version.json`, error tracker releases, RUM and response headers (`X-App-Version` optional).

### 3.3 Handoff from the application build

This playbook consumes the artifact the application produces; it does not
rebuild it. The app build belongs to the frontend contract
(`PLAYBOOK_FRONTEND.md`): `npm ci && npm run build` leaves `dist/` with
content-hashed assets. This playbook adds `config.json` / `version.json`, the
headers, the seal and SBOM, the deploy, the probes and the rollback on that
same copy, environment by environment. A per-environment rebuild, or application
code living in this repo, is an anti-pattern. The reference pair is
`beautiful-react` (app) -> `beautiful-devops-frontend` (deploy).

---

## 4. Hosting targets and recipes

### 4.1 Portable contract (every host must provide)

1. Serve `dist/` over HTTPS/HTTP/2+ with Brotli/gzip.
2. SPA fallback: unknown **non-file** paths return `index.html` with **200** (and API/asset paths never fall back).
3. Header rules (section 5 caching, section 6 security) applied per path.
4. Atomic, versioned releases with instant rollback; previous versions retained.
5. Preview environments per PR.
6. Custom domains with managed TLS; WAF/DDoS available.
7. Logs/metrics exportable; deployment through OIDC-authenticated CI.

### 4.2 Selection matrix

| Host | Best for | Releases/rollback | Previews | Notes |
|---|---|---|---|---|
| **Cloudflare Workers static assets** | Global edge default, simple ops, edge logic | Versioned uploads, **gradual deployments (percentages)**, `rollback` | Preview URLs per version/branch | `_headers`/`_redirects` supported; SPA mode; Workers for API proxying/edge logic; Pages → Workers migration path |
| **AWS S3 + CloudFront** | AWS shops, fine-grained control, WAF/Shield | Versioned prefixes + origin path or **CloudFront KeyValueStore** switch **(verify)** | Per-PR prefix + function/host mapping | **Private bucket + Origin Access Control**; response-headers policy; CloudFront Function for SPA rewrite |
| **AWS Amplify Hosting** | Quick CI/CD + previews inside AWS | Built-in deploy history/rollback | Built-in | Less portable build settings |
| **GCP Firebase Hosting** | GCP shops, simple SPA, channels | Releases with rollback/clone | **Preview channels** with expiry | Rewrites + headers in `firebase.json`; global CDN |
| **GCP Cloud Storage + HTTPS LB + Cloud CDN + Cloud Armor** | Strict GCP enterprise networking | Versioned prefixes + URL map | Per-PR path/host | SPA fallback needs care (bucket 404 semantics) **(verify)**: prefer Firebase Hosting or a tiny Cloud Run/Nginx for rewrites |
| **GCP Cloud Run** | SSR/edge functions, containerized web | Revisions + traffic splitting | Tagged revisions | Min instances to avoid cold starts |
| **Azure Static Web Apps** | Azure shops | Environments/staging slots | PR environments | `staticwebapp.config.json` |
| **DigitalOcean App Platform static / Spaces + CDN** | DO shops, simple ops, S3-compatible tooling | App Platform deploy history + one-click rollback; Spaces: versioned prefixes | Per-branch app or preview build | Spaces is S3-compatible (endpoint override); CDN egress is the cost watch **(verify limits)** |
| **Netlify / Vercel** | Teams already invested; very fast DX | Deploy history, instant rollback, promote | Deploy previews | Watch lock-in, build minutes, enterprise controls |
| **Nginx on Kubernetes** | Air-gapped/on-prem, uniform ops with backend | Digest-pinned images + canary | Preview namespaces | Section 4.6 |

### 4.3 Cloudflare Workers static assets (recipe)

* `wrangler.jsonc` with `assets.directory`, **`not_found_handling: "single-page-application"`**, preview URLs on, observability on (Appendix A).
* `_headers` in `dist/` for caching/security headers (Appendix B); `_redirects` for canonical redirects.
* Deploy: CI uploads a **version** (`wrangler versions upload`), runs smoke tests against the version's preview URL, then **gradually deploys** (`wrangler versions deploy <v>@10% <prev>@90%` … 100%); rollback = deploy the previous version to 100% (`wrangler rollback`) **(verify command syntax for your Wrangler version)**.
* API routing: static assets served directly; `/api/*` is **not** handled here (separate API hostname) or proxied through a Worker with strict allowlisting; avoid running a Worker on every asset request unless required (cost/latency) via `run_worker_first` patterns.
* Security/ops: WAF managed rules, rate limiting, Bot management, cache rules, TLS 1.3, HSTS, custom domains via IaC (Terraform provider), API tokens scoped to the single Worker/zone, stored as environment secrets (or OIDC where supported).

### 4.4 AWS (S3 + CloudFront) recipe

* **Private S3 bucket** (block public access, encryption, versioning), **CloudFront with Origin Access Control**; no bucket website endpoints.
* **Release layout**: `s3://web/releases/<version>/…`; active release selected by the CloudFront **origin path** (IaC apply) or, for instant switching, an edge function reading a **KeyValueStore** entry `active_release` **(verify availability/limits)**; previous releases retained for rollback and version skew.
* **CloudFront Function** (viewer-request) for SPA rewrite: if URI has no file extension and doesn't start with a reserved prefix → `/index.html`; avoid blanket custom error responses that hide real 403/404s.
* **Response headers policy** with the security headers; **cache policies**: `assets/*` long TTL, `index.html`/`config.json` `no-cache`; invalidate only the entrypoints on release (`/index.html`, `/config.json`, `/version.json`).
* WAF (managed rules + rate limiting), Shield as needed, ACM certificates, Route 53 aliases, access logs to S3/CloudWatch, OIDC role scoped to bucket prefix + distribution (Appendix C).

### 4.5 GCP and Azure recipes

* **Firebase Hosting**: `firebase.json` (public dir, SPA rewrite to `/index.html`, headers, cache rules); **preview channels** per PR (`hosting:channel:deploy pr-<n> --expires 3d`); production `deploy` creates a release; rollback via release clone/rollback; Workload Identity Federation from CI (Appendix D).
* **Cloud Storage + HTTPS Load Balancer + Cloud CDN + Cloud Armor** when org policy requires it: backend bucket with CDN, signed headers via the load balancer/Cloud Armor where supported; since bucket 404 semantics don't give SPA rewrites, add a lightweight rewrite layer (Cloud Run/Nginx or Firebase Hosting in front) **(verify)**.
* **Cloud Run** for SSR/edge: container deployed via the backend pipeline (signed image, revisions, traffic splitting, min instances).
* **Azure Static Web Apps**: `staticwebapp.config.json` for routes/headers/fallback, PR staging environments, managed TLS; or Storage static website + Front Door/CDN with WAF for enterprise networking.

### 4.6 Self-hosted (Nginx on Kubernetes)

* Build an **image containing the static bundle** on `nginx-unprivileged` (non-root, read-only FS, no shell) with a hardened `nginx.conf` (SPA fallback, caching, security headers) — Appendix E.
* Deploy like any backend deployable (`DEVOPS_BACKEND` §4): signed image by digest, probes, PDB, HPA, Gateway `HTTPRoute`, canary via weighted backends; behind a CDN/WAF for production.
* Keep previous image digests for rollback; config via mounted ConfigMap (`config.json`).

### 4.7 Netlify/Vercel (when chosen)

Use their immutable deploys and instant rollback/promotion; **do not rebuild for production** (promote the verified deploy); enforce the same headers/CSP, OIDC or scoped tokens, protected production environment, build isolation, audit logs, and avoid proprietary runtime APIs in application code.

### 4.8 DigitalOcean (App Platform static or Spaces + CDN)

Two conformant shapes; the portable contract of §4.1 binds both:

* **App Platform static site**: build command + output directory, deployed from Git or from the container registry (App Platform runs the build in isolation); built-in CDN; production deploys gated by a **scoped deploy token** held in the CI secrets manager (never a long-lived account key); rollbacks redeploy a previous deployment from the app's deploy history. Managed container platforms for SSR/edge services follow the backend pipeline (D3: App Platform as the low-ops option).
* **Spaces object storage + CDN edge** (S3-compatible endpoint; standard aws-compatible tooling with the endpoint override): immutable hashed assets under versioned prefixes, the mutable `index.html` at the root, cache and security headers applied the Spaces way (or via a reverse-proxy edge where header control is insufficient **(verify)**); rollback re-syncs the previous verified build.
* Carry over from the other recipes: same headers/CSP, protected production environment, CI deploy from a verified build (do not rebuild for production), and the cost watch on CDN egress. Service names and limits verified against https://docs.digitalocean.com/products/app-platform/ and /products/spaces/ (2026-12-14).

---

## 5. Caching, versioning and version skew

### 5.1 Cache policy

| Path | `Cache-Control` | Notes |
|---|---|---|
| `/assets/*` (hashed) | `public, max-age=31536000, immutable` | Never mutate; new build = new hashes |
| `/index.html`, `/config.json`, `/version.json` | `no-cache` (or `max-age=0, must-revalidate`) + `ETag` | Revalidated on each navigation; small |
| Fonts/images (hashed) | Long immutable | Preload critical fonts; subset |
| `/.well-known/*`, `robots.txt` | Short TTL (e.g., 1 h) | |
| HTML for authenticated SSR pages | `private, no-store` | Never shared-cache user-specific HTML |

Compression: Brotli (and zstd where supported) for text; HTTP/2 and HTTP/3 enabled; `stale-while-revalidate` only for non-critical JSON from the edge.

### 5.2 Retention and skew

* **Retain assets of the previous N releases** (e.g., 14 days or N=5) in the origin so tabs left open on an old shell can still load lazy chunks; clean up by lifecycle rule afterwards.
* The app **polls `/version.json`** (low frequency, on focus/visibility) and shows a **non-blocking "new version available — refresh"** prompt; critical updates can force a refresh via `minApi`/remote config.
* **Chunk-load error recovery**: on dynamic import failure, reload once (guarded against loops) and report to RUM.
* **API compatibility**: backend changes are additive within `/api/v1`; breaking changes get `v2` + deprecation window; clients send `X-Client: web/<version>`; backend may answer `upgrade-required` (UX shows an update screen).

### 5.3 Purging

Release flow invalidates only entrypoints; avoid wildcard purges; for Cloudflare use cache rules/purge by URL/tag; track hit ratio and origin load.

### 5.4 Service workers

Avoid unless the product needs offline/PWA features; if used: scope narrowly, version with the release, never cache API responses with auth, include an **unregister kill switch** via remote config, and test update flows (stale SW is a classic outage source).

---

## 6. Security headers and edge configuration

| Control | Standard |
|---|---|
| **CSP** | `default-src 'self'; script-src 'self' [nonce/hash]; style-src 'self' [nonce/hash]; img-src 'self' data: <cdn>; font-src 'self'; connect-src 'self' <api origin> <realtime origin> <telemetry>; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'`; `report-to` endpoint; Trusted Types where feasible |
| **HSTS** | `max-age=31536000; includeSubDomains`; **preload only after** verifying every subdomain supports HTTPS |
| **Other headers** | `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy` minimal, COOP/CORP/COEP only if cross-origin isolation is required |
| **Third-party scripts** | Avoid; if needed: SRI, pinned versions, CSP allowlist, privacy review (`AUDIT` §13) |
| **CORS** | Configured on the API (explicit origins), not via wildcard at the edge |
| **WAF/bot/DDoS** | Managed rules, rate limits on `/api` and auth endpoints, geo/ASN rules by policy; challenge pages accessible (WCAG) |
| **Robots/indexing** | `/admin/*`, `/partner/*`, `/app/*` carry `X-Robots-Tag: noindex`; public pages indexable |
| **Tenant subdomains** | If using `<tenant>.app.example.com`: cookie scoping, CSP/CORS wildcards, certificate strategy (wildcard), takeover protection; prefer path-based tenants unless required |
| **Secrets** | None in the bundle/edge config; edge functions use platform secret stores; scanning of `dist/` for secrets |
| **security.txt, CSP reports** | `/.well-known/security.txt`; CSP violation reports reviewed weekly |

CSP is **tested** in e2e (no violations on critical flows) and changes need security review (`MASTER` §6.2 fan-out for header/CSP changes).

---

## 7. Environments and previews

| Environment | Hosting | Backend | Data | Access |
|---|---|---|---|---|
| **Preview (per PR)** | Host preview URL (CF preview URL / Firebase channel / Netlify-Vercel preview / S3 prefix + function) | Preview API namespace (`DEVOPS_BACKEND` §9) | Synthetic | Protected (SSO/password/IP), `noindex` |
| **Staging** | Production-like host config | Staging API | Synthetic prod-shaped | SSO |
| **Production** | Production host/zone | Production API | Real | Public per product |

Preview rules: **TTL and auto-delete** on merge/close; `config.json` generated for the preview's API URL; test IdP/test tenant; PR comment with URL and check results; **automated checks on the preview**: Playwright smoke + axe a11y + visual regression + Lighthouse CI (`UI_UX` §17); never point previews at production APIs or data.

---

## 8. Release and rollout

### 8.1 Flow

```text
PR merge → build once (artifact D) → sign/attest/SBOM → deploy to staging (config.json for staging) → e2e, a11y, perf, visual
→ release tag web/v1.9.0 → approval → upload version V (not live) → smoke on V's preview URL → gradual/canary → health gates → 100% → seal evidence
Rollback: re-point alias/active_release to previous version (seconds) → verify → incident note
```

### 8.2 Rollout strategies

| Strategy | Mechanism |
|---|---|
| **Atomic switch** (default) | Alias/origin path/KV entry points to the new version; previous retained |
| **Percentage canary** | Cloudflare gradual deployments; edge function hashing users/sessions to buckets; CDN weighted origins |
| **Header/cookie canary** | Internal users/test tenants see the new version first (edge rule) |
| **Per-tenant allowlist** | Config at the edge or remote config toggles bundles/features |
| **Feature flags** | Ship dark; enable progressively via remote config (owner + expiry) |

### 8.3 Health gates (automatic)

* **RUM**: LCP/INP/CLS p75 vs baseline, JS error rate per release, **chunk-load failure rate**, unhandled promise rejections; **API errors attributed to the new release**; login/checkout/critical-journey success; bounce on first paint.
* **Synthetic**: critical journeys from several regions against the new version.
* **Stale/missing metrics halt the rollout**; thresholds and bake times per step (e.g., 5% → 25% → 50% → 100%, 10–30 min each).

### 8.4 Compatibility ordering with the backend

1. Backend **expand** release (additive API/schema) ships first.
2. Frontend release ships (uses new capability behind a flag if needed).
3. Backend **contract** release (remove old behavior) ships only after the old frontend versions fall below the support threshold (RUM version distribution) or after the grace window.

### 8.5 Maintenance and incident modes

A static **maintenance page** and a **read-only banner** configurable via remote config/edge; kill switches for features; status page link in the shell; incident runbooks (`DEVOPS` Appendix D).

---

## 9. Observability for frontends

| Signal | Implementation |
|---|---|
| **RUM** | `web-vitals` (LCP, INP, CLS, TTFB) with release/route/device-class/country dimensions; sampling and consent-aware; budgets as SLOs (p75) |
| **Errors** | Error tracker with **private source maps per release**, breadcrumbs without PII, correlation ID from API errors; release health (crash-free sessions) |
| **Synthetics** | Scripted journeys (login, key CRUD, dashboard load) per region; alert on failures/regressions |
| **CDN/edge** | Cache hit ratio, 4xx/5xx by path, WAF blocks, origin latency/egress; logs shipped to the central store |
| **Release markers** | Annotate dashboards with version, rollout %, flags state |
| **Privacy** | RUM/analytics honor consent; no PII in URLs or events; retention limits (`UI_UX` §15) |

---

## 10. Performance gates

| Gate | Target (starting points) |
|---|---|
| App-shell JS per route (gzip) | ≤ 200 KB (calibrate); per-`{userType}` chunks lazy |
| **LCP / INP / CLS (p75)** | ≤ 2.5 s / ≤ 200 ms / ≤ 0.1 |
| Lighthouse CI (preview) | Performance, accessibility, best-practices budgets; regressions fail PR |
| Third-party scripts | Allowlisted, async/deferred, measured |
| Images/fonts | Responsive formats (AVIF/WebP), `font-display`, preloads; no layout shift |
| Cold-cache and warm-cache budgets | Both measured; slow-network profile (e.g., 4G slow) included |

---

## 11. SSR and edge functions (when used)

* Choose runtime by need: Workers, Cloud Run, Lambda@Edge/CloudFront Functions, Vercel/Netlify functions; keep functions **small, stateless and observable**; cold-start and CPU-time limits tested.
* **Caching**: public pages cached with `s-maxage` + tag purge; authenticated HTML `private, no-store`; `Vary` correctness; no user data in shared caches.
* **Secrets** only in platform secret stores; functions call the API with **short-lived, scoped tokens** (no passthrough of user tokens beyond intended audience).
* Deploy as signed artifacts (Worker script bundle/container) via the same pipeline; progressive rollout and rollback identical to static releases.

---

## 12. DNS, TLS and domains

DNS as code (low TTL before cutovers); apex/`www` canonicalization; managed certificates with automatic renewal and expiry alerts; CAA records; HTTPS-only with HSTS; separate hostnames for app, API, realtime, assets/CDN, status; email-domain security (SPF/DKIM/DMARC) managed separately; multi-region/CDN failover by ADR; registrar lock and 2FA, domain ownership documented to prevent takeover.

---

## 13. Cost and operations

Track requests, egress and cache hit ratio per environment; set budgets/alerts; **auto-expire previews**; lifecycle rules delete old releases beyond retention; keep build minutes in check (cache lockfile-keyed dependencies, avoid rebuilding unchanged packages); right-size WAF/bot features to risk.

---

## 14. Compliance and evidence

Release evidence for each web release (`DEVOPS` §8): artifact checksums, SBOM, provenance, test/a11y/visual/Lighthouse reports, CSP report summary, third-party inventory (privacy), accessibility statement/ACR link in the footer (`UI_UX` §13.2), approvals and rollout log. EAA/ADA readiness evidence is produced by the a11y suites. CRA applicability for distributed web apps is limited, but self-hosted bundles shipped to customers follow the on-prem rules (`DEVOPS_BACKEND` §13).

---

## 15. Working with Claude Code and automation

* Agents generate headers, redirects, IaC and workflows via PRs; production deploy credentials stay with the pipeline; preview URLs are used for **screenshot-based verification loops** (Playwright) before review.
* Skills: `new-web-deploy` (host recipe + headers + preview + workflows), `csp-review` (diff CSP against actual resource usage), `cache-policy-check`, `release-readiness-web` (compile evidence), `rum-regression-analysis` (read-only).
* CSP/headers/edge-function changes use the **security fan-out review** (`MASTER` §6.2); version-skew changes use the contract-change recipe (`MASTER` §6.3).

---

## 16. Anti-patterns (reject in review)

| Anti-pattern | Why it fails |
|---|---|
| Rebuilding the bundle per environment or baking environment values | Untested bytes; config drift |
| Caching `index.html` for a long time; mutating hashed assets | Stale shells, broken chunks |
| Deleting old assets immediately after release | Users on old tabs hit 404 chunk loads |
| SPA fallback that returns 200 for missing assets/API paths | Hidden errors; wrong MIME types |
| Public S3/GCS buckets; website endpoints without OAC/auth | Data exposure, bypassed WAF |
| Secrets, API keys or private tokens in the bundle/edge config | Immediate compromise |
| Weak/absent CSP; `unsafe-inline`/`unsafe-eval` as a crutch | XSS impact amplification |
| Production deploy from laptops or with long-lived tokens | Unreviewed, unauditable changes |
| Previews against production data/APIs; previews without TTL | Data leak, cost |
| Frontend "contract" releases that break older backend/clients | Outages during rollout |
| Service worker without update/kill strategy | Unrecoverable stale clients |
| Admin pages indexable or cached publicly with user data | Privacy leak |
| Third-party scripts without SRI/review | Supply-chain risk |

---

## 17. Definition of done and checklists

### 17.1 New frontend deployment DoD

- [ ] Artifact built once, hashed assets, `version.json`, SBOM, checksums, signature/provenance.
- [ ] Runtime `config.json` schema-validated; no secrets in `dist/` (scan green).
- [ ] Host recipe implemented as IaC; SPA fallback, headers, cache policy, compression, HTTP/2+.
- [ ] Release layout with atomic switch, retained previous versions, tested rollback.
- [ ] Preview per PR with synthetic data, TTL, automated smoke/a11y/visual/Lighthouse.
- [ ] CSP and security headers reviewed; CSP report endpoint monitored.
- [ ] RUM, error tracking with private source maps, synthetics, release markers.
- [ ] Version-skew policy (retention, version polling, chunk-recovery) implemented.
- [ ] OIDC deployment role scoped to the target; protected production environment.

### 17.2 Per-release checklist

- [ ] Evidence bundle sealed; staging e2e/a11y/perf green; backend compatibility order confirmed.
- [ ] Smoke on the new version's preview URL; canary plan and gates set.
- [ ] RUM and error rates monitored through bake; rollback path verified.
- [ ] Old assets retained; cache purge limited to entrypoints.

### 17.3 Platform acceptance checklist

- [ ] All web deployables use the same portable contract and pipeline template.
- [ ] No console-only configuration; DNS/WAF/CDN as code.
- [ ] Rollback drilled each release train; time-to-restore measured.
- [ ] Cost, cache-hit and preview-TTL dashboards in place.

---

## Appendix A — Cloudflare `wrangler.jsonc` (sketch; verify keys for your Wrangler version)

```jsonc
{
  "$schema": "node_modules/wrangler/config-schema.json",
  "name": "heimdall-web",
  "compatibility_date": "2026-11-01",
  "assets": {
    "directory": "./dist",
    "not_found_handling": "single-page-application",
    "html_handling": "auto-trailing-slash"
  },
  "preview_urls": true,
  "observability": { "enabled": true },
  "routes": [{ "pattern": "app.example.com", "custom_domain": true }]
}
```

## Appendix B — `_headers` (Cloudflare/Netlify-style; adapt per host)

```text
/assets/*
  Cache-Control: public, max-age=31536000, immutable
/index.html
  Cache-Control: no-cache
/config.json
  Cache-Control: no-cache
/version.json
  Cache-Control: no-cache
/*
  Strict-Transport-Security: max-age=31536000; includeSubDomains
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: camera=(), microphone=(), geolocation=()
  Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: https://cdn.example.com; font-src 'self'; connect-src 'self' https://api.example.com wss://rt.example.com; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'
/admin/*
  X-Robots-Tag: noindex, nofollow
```

## Appendix C — AWS S3 + CloudFront (Terraform sketch)

```hcl
resource "aws_cloudfront_origin_access_control" "web" {
  name = "web-oac"  origin_access_control_origin_type = "s3"  signing_behavior = "always"  signing_protocol = "sigv4"
}
resource "aws_cloudfront_response_headers_policy" "security" {
  name = "web-security"
  security_headers_config {
    strict_transport_security { access_control_max_age_sec = 31536000  include_subdomains = true  override = true }
    content_type_options { override = true }
    referrer_policy { referrer_policy = "strict-origin-when-cross-origin"  override = true }
    content_security_policy { content_security_policy = var.csp  override = true }
  }
}
resource "aws_cloudfront_distribution" "web" {
  enabled = true  default_root_object = "index.html"  http_version = "http2and3"
  origin { domain_name = aws_s3_bucket.web.bucket_regional_domain_name  origin_id = "s3"  origin_path = "/releases/${var.active_release}"
           origin_access_control_id = aws_cloudfront_origin_access_control.web.id }
  default_cache_behavior {
    target_origin_id = "s3"  viewer_protocol_policy = "redirect-to-https"  compress = true
    cache_policy_id = var.cache_policy_revalidate  response_headers_policy_id = aws_cloudfront_response_headers_policy.security.id
    function_association { event_type = "viewer-request"  function_arn = aws_cloudfront_function.spa_rewrite.arn }
  }
  ordered_cache_behavior { path_pattern = "assets/*"  target_origin_id = "s3"  viewer_protocol_policy = "redirect-to-https"  compress = true  cache_policy_id = var.cache_policy_immutable }
  web_acl_id = aws_wafv2_web_acl.web.arn
  # restrictions/viewer_certificate omitted; deploy role: s3:PutObject on releases/*, cloudfront:CreateInvalidation (entrypoints), no wildcard
}
```

## Appendix D — Firebase Hosting `firebase.json`

```json
{
  "hosting": {
    "public": "dist",
    "ignore": ["**/.*", "**/node_modules/**"],
    "rewrites": [{ "source": "**", "destination": "/index.html" }],
    "headers": [
      { "source": "/assets/**", "headers": [{ "key": "Cache-Control", "value": "public, max-age=31536000, immutable" }] },
      { "source": "/index.html", "headers": [{ "key": "Cache-Control", "value": "no-cache" }] },
      { "source": "**", "headers": [
        { "key": "Strict-Transport-Security", "value": "max-age=31536000; includeSubDomains" },
        { "key": "X-Content-Type-Options", "value": "nosniff" },
        { "key": "Content-Security-Policy", "value": "default-src 'self'; connect-src 'self' https://api.example.com; frame-ancestors 'none'; object-src 'none'; base-uri 'none'" } ] }
    ]
  }
}
```

Preview: `firebase hosting:channel:deploy pr-123 --expires 3d` (CI authenticates via Workload Identity Federation).

## Appendix E — Self-hosted Nginx image (unprivileged) and config

```dockerfile
FROM nginxinc/nginx-unprivileged:stable-alpine@sha256:<digest>
COPY dist/ /usr/share/nginx/html/
COPY nginx.conf /etc/nginx/conf.d/default.conf
USER 101
```

```nginx
server {
  listen 8080;
  root /usr/share/nginx/html;
  gzip on; gzip_types text/css application/javascript application/json image/svg+xml;
  add_header X-Content-Type-Options nosniff always;
  add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
  add_header Content-Security-Policy "default-src 'self'; connect-src 'self' https://api.example.com; frame-ancestors 'none'; object-src 'none'; base-uri 'none'" always;
  location /assets/ { expires 1y; add_header Cache-Control "public, immutable"; try_files $uri =404; }
  location = /index.html { add_header Cache-Control "no-cache"; }
  location = /config.json { add_header Cache-Control "no-cache"; }
  location / { try_files $uri /index.html; }     # SPA fallback for non-file paths
}
```

## Appendix F — Generic deploy workflow (build once; OIDC; protected production)

```yaml
jobs:
  build:
    runs-on: ubuntu-24.04
    permissions: { contents: read, id-token: write, attestations: write }
    steps:
      - uses: actions/checkout@<sha>
      - run: pnpm install --frozen-lockfile --ignore-scripts && pnpm build && pnpm test:budgets
      - run: ./scripts/seal-dist.sh        # version.json, checksums, SBOM, secrets scan on dist/
      - uses: actions/attest-build-provenance@<sha>
        with: { subject-path: "dist/**" }
      - uses: actions/upload-artifact@<sha>
        with: { name: web-dist, path: dist }
  deploy-staging:
    needs: build
    environment: staging
    permissions: { id-token: write, contents: read }
    steps: [download-artifact, render-config(staging), deploy-host(staging), smoke+a11y+lighthouse]
  deploy-prod:
    needs: deploy-staging
    environment: production            # required reviewers
    permissions: { id-token: write, contents: read }
    steps: [download-artifact, verify-attestation, render-config(prod), upload-version, smoke-on-version-url, gradual-or-atomic-switch, watch-gates, seal-evidence]
```

## Appendix G — Runtime config loader pattern

```ts
// boot.ts — build once, configure at runtime
const raw = await fetch('/config.json', { cache: 'no-store' }).then(r => r.json());
const config = ConfigSchema.strict().parse(raw);          // fail fast with a friendly error screen if invalid
// config: { apiBaseUrl, realtimeUrl, tenantBranding, flagsUrl, sentryPublicDsn, build: { version, commit } }  — NO secrets
const sdk = createSdk({ baseUrl: config.apiBaseUrl, clientInfo: `web/${config.build.version}` });
```

## Appendix H — Rollback runbook (web)

```text
1. Confirm symptom and scope (RUM/error tracker/synthetics). 2. Re-point to previous version (alias / active_release / `wrangler rollback` / Firebase rollback).
3. Purge only entrypoints if the host needs it. 4. Verify synthetics and RUM recovery; keep the bad version for forensics (not live).
5. If caused by backend contract mismatch: apply backend expand/forward-fix or kill switch. 6. Incident note: version, digest, gates that missed it, follow-up tests.
```
