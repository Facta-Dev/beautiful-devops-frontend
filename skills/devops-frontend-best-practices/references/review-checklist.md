# Review checklist - digest of PLAYBOOK_DEVOPS_FRONTEND.md §16, §17

§N cites a section of `PLAYBOOK_DEVOPS_FRONTEND.md`. Every item names where
it comes from, so a finding can cite the rule it breaks.

## 1. The anti-pattern table (§16) - reject in review

| Anti-pattern | Why it fails |
|---|---|
| Rebuilding the bundle per environment, or baking environment values | Untested bytes; configuration drift |
| Caching `index.html` for a long time; mutating hashed assets | Stale shells; broken chunks |
| Deleting the old assets immediately after a release | Users on old tabs hit a 404 chunk load |
| An SPA fallback that returns 200 for missing assets and API paths | Hidden errors; wrong MIME types |
| Public S3 or GCS buckets; website endpoints without OAC or auth | Data exposure; a bypassed WAF |
| Secrets, API keys or private tokens in the bundle or the edge config | Immediate compromise |
| A weak or absent CSP; `unsafe-inline` or `unsafe-eval` as a crutch | Amplifies the impact of an XSS |
| Production deploys from a laptop, or with long-lived tokens | Unreviewed, unauditable changes |
| Previews against production data or APIs; previews without a TTL | Data leak; cost |
| A frontend "contract" release that breaks older clients | Outages during the rollout |
| A service worker without an update or kill strategy | Unrecoverable stale clients |
| Indexable admin pages, or pages cached publicly with user data | Privacy leak |
| Third-party scripts without SRI and review | Supply-chain risk |

## 2. The DoD for a new frontend deployment (§17.1)

- [ ] The artifact is built once, with hashed assets, `version.json`, an
      SBOM, checksums, and a signature or provenance attestation.
- [ ] The runtime `config.json` is schema-validated, and the secrets scan on
      `dist/` is green.
- [ ] The host recipe is implemented as IaC, with the SPA fallback, the
      headers, the cache policy, compression and HTTP/2 or newer.
- [ ] The release layout has an atomic switch, retains the previous versions,
      and the rollback has been tested.
- [ ] Every PR gets a preview, with synthetic data, a TTL, and the automated
      smoke, a11y, visual and Lighthouse checks.
- [ ] The CSP and the security headers are reviewed, and the CSP report
      endpoint is monitored.
- [ ] RUM, the error tracker with private source maps, and the synthetics are
      in place, with release markers.
- [ ] The version-skew policy is implemented: retention, version polling and
      chunk-load recovery.
- [ ] The deploy role is OIDC and scoped to the target, and production is a
      protected environment.

## 3. The per-release checklist (§17.2)

- [ ] The evidence bundle is sealed; the staging e2e, a11y and performance
      checks are green; the backend compatibility order is confirmed.
- [ ] The new version's preview URL was smoked; the canary plan and the
      gates are set.
- [ ] RUM and the error rates are monitored through the bake time, and the
      rollback path is verified.
- [ ] The old assets are retained, and the cache purge touched the
      entrypoints only.

## 4. The platform acceptance checklist (§17.3)

- [ ] Every web deployable uses the same portable contract and the same
      pipeline template.
- [ ] No console-only configuration; DNS, WAF and the CDN are as code.
- [ ] The rollback is drilled on every release train, and the
      time-to-restore is measured.
- [ ] The cost, cache-hit and preview-TTL dashboards are in place.

## 5. The per-surface checklist

### The artifact (dist/)

- [ ] The names under `assets/` carry a content hash, and `index.html`
      references the hashed names (§3.1, §3.2).
- [ ] `config.json` carries `apiBaseUrl` and `build.version` /
      `build.commit`, and nothing secret (§3.2, §6).
- [ ] `version.json` carries `version`, `commit` and `minApi` (§5.2).
- [ ] `checksums.sha256` covers every file in `dist/`, and `sbom.cdx.json`
      is present (§3.2, §14).
- [ ] No source map is deployed publicly (§3.2).

### The build

- [ ] The install is frozen (`--frozen-lockfile`, `--ignore-scripts`) with a
      pinned Node and package manager (§3.2).
- [ ] The bundle budgets are declared in `budgets.json`, and CI runs the
      check as a failing step (§3.2, §10).
- [ ] The Web Vitals thresholds are declared: LCP ≤ 2.5 s, INP ≤ 200 ms,
      CLS ≤ 0.1 at p75 (§10).

### The edge

- [ ] `/assets/*` is `public, max-age=31536000, immutable` (§5.1).
- [ ] `/index.html`, `/config.json` and `/version.json` are `no-cache` (§5.1).
- [ ] HSTS, `nosniff`, `Referrer-Policy` and `Permissions-Policy` are set
      (§6).
- [ ] The CSP sets `frame-ancestors 'none'` and `object-src 'none'`, with no
      `unsafe-inline` and no `unsafe-eval` (§6).
- [ ] `/admin/*` carries `X-Robots-Tag: noindex` (§6).
- [ ] The SPA fallback does not swallow a missing asset or an API path (§4.1).

### The release

- [ ] The previous releases are retained, and the purge touches the
      entrypoints only (§5.2, §5.3).
- [ ] The workflow uploads a version that is not live, smokes that version's
      own URL, and rolls out gradually (§8.1).
- [ ] The rollout is gated on RUM, error rate and chunk-load failures, and a
      stale metric halts it (§8.3).
- [ ] The rollback re-points the alias, and `ROLLBACK.md` states the
      re-point, the verification and the incident note (§8.1, App. H).
- [ ] The artifact is signed and verified before it is published (§3.2).
- [ ] The deploy uses OIDC, and production is a protected environment (§4.1).

### The previews

- [ ] Every PR gets a preview URL, with synthetic data, a TTL and
      auto-delete (§7).
- [ ] The preview runs the smoke, a11y, visual and Lighthouse checks (§7).
- [ ] The preview never points at a production API or production data (§7).

## 6. What the lint rules cover

| Rule | Surfaces it reads |
|---|---|
| `assets-immutable-hashed` | `dist/assets/**`, `dist/index.html` |
| `no-secrets-in-dist` | every file under `dist/` |
| `config-schema-validated` | `dist/config.json`, `config.schema.json`, `src/boot.ts` |
| `cache-headers-correct` | `_headers`, `nginx.conf`, `firebase.json` |
| `security-headers-present` | `_headers`, `nginx.conf`, `firebase.json` |
| `version-skew-retained` | `deploy.yaml`, `dist/version.json` |
| `build-budgets-enforced` | `budgets.json`, `.github/workflows/**` |
| `artifact-signed-checksummed` | `checksums.sha256`, `sbom.cdx.json`, `.github/workflows/**` |
| `rollback-health-gates` | `.github/workflows/**`, `ROLLBACK.md` |

The engine reads the Cloudflare/Netlify `_headers` shape, the nginx
`add_header` shape and the Firebase `firebase.json` shape for the header
rules. The `wrangler.jsonc` shape carries the assets and the routes, not the
headers, so the header rules read the `_headers` file inside `dist/` for a
Cloudflare Workers deploy.
