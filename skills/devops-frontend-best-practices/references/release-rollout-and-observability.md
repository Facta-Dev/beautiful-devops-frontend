# Release, rollout and observability - digest of PLAYBOOK_DEVOPS_FRONTEND.md §7-§14, App. F/H

§N cites a section of `PLAYBOOK_DEVOPS_FRONTEND.md`.

## 1. Environments and previews (§7)

| Environment | Hosting | Backend | Data | Access |
|---|---|---|---|---|
| Preview (per PR) | Host preview URL (a Cloudflare preview URL, a Firebase channel, a Netlify/Vercel preview, an S3 prefix with a function) | Preview API namespace | Synthetic | Protected (SSO, password or IP), `noindex` |
| Staging | Production-like host config | Staging API | Synthetic, production-shaped | SSO |
| Production | Production host or zone | Production API | Real | Public per product |

Preview rules:

- a **TTL with auto-delete** on merge or close;
- a `config.json` generated for the preview's API URL;
- a test IdP and a test tenant;
- a **PR comment** with the URL and the check results;
- **automated checks on the preview**: a Playwright smoke test, an axe
  accessibility pass, visual regression and Lighthouse CI;
- **never** point a preview at a production API or production data.

The preview TTL is a cost control and a data control at the same time: an
unexpired preview keeps a deploy environment alive, and a preview left
pointed at production leaks production data into a low-trust environment.

## 2. The release flow (§8.1)

```text
PR merge -> build once (artifact D) -> sign/attest/SBOM -> deploy to staging (config.json for staging)
-> e2e, a11y, perf, visual -> release tag web/v1.9.0 -> approval -> upload version V (not live)
-> smoke on V's preview URL -> gradual/canary -> health gates -> 100% -> seal evidence
Rollback: re-point the alias or active_release to the previous version (seconds) -> verify -> incident note
```

Every step exists for a reason:

- **Build once**: the bytes that passed staging are the bytes that go live.
  A rebuild is a different artifact, so the staging evidence no longer
  applies to it.
- **Sign and attest**: the artifact's provenance is checkable, and the deploy
  job verifies the signature before publishing.
- **Upload a version that is not live**: the new version is uploaded under
  its own URL. Smoking that URL tests the version, not the alias, which
  still points at the old release.
- **Gradual rollout**: a percentage of traffic sees the new version first.
- **Health gates**: the rollout stops on a regression.
- **Seal evidence**: the release record outlives the pipeline run.

## 3. Rollout strategies (§8.2)

| Strategy | Mechanism |
|---|---|
| Atomic switch (default) | The alias, origin path or KeyValueStore entry points at the new version; the previous one is retained |
| Percentage canary | Cloudflare gradual deployments; an edge function hashing users or sessions into buckets; weighted CDN origins |
| Header or cookie canary | Internal users and test tenants see the new version first, through an edge rule |
| Per-tenant allowlist | Configuration at the edge or in remote config toggles bundles and features |
| Feature flags | Ship dark, then enable progressively through remote config, with an owner and an expiry |

## 4. Health gates (§8.3)

- **RUM**: LCP, INP and CLS p75 against the baseline; the JS error rate per
  release; the **chunk-load failure rate**; unhandled promise rejections; API
  errors attributed to the new release; login, checkout and other
  critical-journey success; the bounce on first paint.
- **Synthetic**: the critical journeys from several regions, against the new
  version.
- **Stale or missing metrics halt the rollout.** Thresholds and bake times
  per step (for example 5% -> 25% -> 50% -> 100%, 10 to 30 minutes each).

A gate that cannot fail is not a gate. A missing metric must halt the
rollout, not be treated as a pass.

## 5. Compatibility ordering with the backend (§8.4)

1. The backend **expand** release (additive API or schema) ships first.
2. The **frontend** release ships, using the new capability behind a flag if
   it has to.
3. The backend **contract** release (removing the old behavior) ships only
   after the old frontend versions fall below the support threshold (from
   the RUM version distribution) or after the grace window.

The frontend contract release that breaks older clients is an anti-pattern:
it turns a rolling deploy into an outage for every user on an old shell.

## 6. Maintenance and incident modes (§8.5)

A static **maintenance page** and a **read-only banner**, both configurable
through remote config or at the edge; kill switches for features; a status
page link in the shell; and incident runbooks.

## 7. Observability (§9)

| Signal | Implementation |
|---|---|
| RUM | `web-vitals` (LCP, INP, CLS, TTFB) with release, route, device-class and country dimensions; sampling and consent-aware; budgets as SLOs at p75 |
| Errors | An error tracker with private source maps per release, breadcrumbs without PII, a correlation id from API errors, and release health |
| Synthetics | Scripted journeys (login, key CRUD, dashboard load) per region, alerting on failures and regressions |
| CDN and edge | Cache hit ratio, 4xx and 5xx by path, WAF blocks, origin latency and egress; logs shipped to the central store |
| Release markers | Dashboards annotated with version, rollout percentage and flag state |
| Privacy | RUM and analytics honor consent; no PII in URLs or events; retention limits |

## 8. Performance gates (§10)

| Gate | Target |
|---|---|
| App-shell JS per route (gzip) | ≤ 200 KB (calibrate); per-`{userType}` chunks lazy |
| LCP, INP, CLS (p75) | ≤ 2.5 s, ≤ 200 ms, ≤ 0.1 |
| Lighthouse CI (preview) | Performance, accessibility and best-practices budgets; a regression fails the PR |
| Third-party scripts | Allowlisted, async or deferred, measured |
| Images and fonts | Responsive formats (AVIF, WebP), `font-display`, preloads, no layout shift |
| Cold and warm cache budgets | Both measured; a slow-network profile included |

## 9. SSR and edge functions (§11)

Choose the runtime by need (Workers, Cloud Run, Lambda@Edge or CloudFront
Functions, Vercel or Netlify functions). Keep the functions small, stateless
and observable; test the cold-start and CPU-time limits. Cache public pages
with `s-maxage` and a tag purge; authenticated HTML is `private, no-store`;
`Vary` has to be correct; no user data in a shared cache. Secrets live in the
platform secret stores, and a function calls the API with a short-lived,
scoped token - never by passing a user's token through. Deploy the function
as a signed artifact through the same pipeline, with the same progressive
rollout and the same rollback.

## 10. DNS, TLS and domains (§12)

DNS as code with a low TTL before a cutover; apex and `www`
canonicalization; managed certificates with automatic renewal and expiry
alerts; CAA records; HTTPS-only with HSTS; separate hostnames for the app,
the API, realtime, assets or CDN, and the status page; SPF, DKIM and DMARC
managed separately; multi-region or CDN failover by ADR; and a registrar
lock with 2FA, with domain ownership documented to prevent a takeover.

## 11. Cost and operations (§13)

Track requests, egress and the cache hit ratio per environment, with budgets
and alerts. Auto-expire the previews. Lifecycle rules delete the old
releases beyond the retention window. Keep the build minutes in check (cache
the dependencies by lockfile key, do not rebuild unchanged packages), and
right-size the WAF and bot features to the risk.

## 12. Compliance and evidence (§14)

Per web release: the artifact checksums, the SBOM, the provenance
attestation, the test, a11y, visual and Lighthouse reports, a CSP report
summary, the third-party inventory, the accessibility statement, the
approvals and the rollout log.

## 13. The generic deploy workflow (App. F)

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

Note the budget check in the build step, the attestation, and the protected
production environment.

The release layout and its retention and purge policy, as the deploy config
that carries them:

```yaml
release:
  name: web@v1.9.0
  retention:
    previous_releases: 5
    days: 14
  purge:
    paths:
      - /index.html
      - /config.json
      - /version.json
```

The previous releases stay reachable, and the purge touches the entrypoints
only (§5.2, §5.3).

## 14. The rollback runbook (App. H)

```text
1. Confirm the symptom and the scope (RUM, error tracker, synthetics).
2. Re-point to the previous version (the alias, active_release, `wrangler rollback`, a Firebase rollback).
3. Purge only the entrypoints if the host needs it.
4. Verify the synthetics and the RUM recovery; keep the bad version for forensics (not live).
5. If a backend contract mismatch caused it: apply the backend expand/forward-fix or the kill switch.
6. Incident note: version, digest, the gates that missed it, the follow-up tests.
```

The rollback is a re-point, and it takes seconds. That is the payoff of the
versioned-release layout: the slow part is the decision, not the action.
