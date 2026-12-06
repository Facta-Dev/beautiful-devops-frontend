# Hosting and the edge - digest of PLAYBOOK_DEVOPS_FRONTEND.md §4, App. A/C/D/E

§N cites a section of `PLAYBOOK_DEVOPS_FRONTEND.md`. Dated host claims carry
the playbook's `(verify)` marks: verify them at adoption, not from memory.

## 1. The portable contract (§4.1)

Every host must provide these seven properties. A host that cannot is not a
candidate; a host that provides all seven can be swapped for another without
touching application code.

1. Serve `dist/` over HTTPS with HTTP/2 or newer, and compress with Brotli
   or gzip.
2. **SPA fallback**: an unknown non-file path returns `index.html` with
   `200`. API and asset paths never fall back - a missing asset must stay a
   `404`, not an HTML page with the wrong MIME type.
3. Header rules applied per path: the cache policy (§5) and the security
   headers (§6).
4. Atomic, versioned releases with instant rollback; previous versions
   retained.
5. Preview environments per pull request.
6. Custom domains with managed TLS; WAF and DDoS available.
7. Logs and metrics exportable; deployment through OIDC-authenticated CI.

## 2. The selection matrix (§4.2)

| Host | Best for | Releases and rollback | Previews | Notes |
|---|---|---|---|---|
| Cloudflare Workers static assets | Global edge default, simple ops | Versioned uploads, gradual deployments (percentages), `rollback` | Preview URLs per version or branch | `_headers`/`_redirects` supported; SPA mode; Pages to Workers migration path |
| AWS S3 + CloudFront | AWS shops, fine-grained control, WAF/Shield | Versioned prefixes with an origin path or a CloudFront KeyValueStore switch `(verify)` | Per-PR prefix with function or host mapping | Private bucket with Origin Access Control; a response-headers policy; a CloudFront Function for the SPA rewrite |
| AWS Amplify Hosting | Quick CI/CD with previews inside AWS | Built-in deploy history and rollback | Built-in | Less portable build settings |
| GCP Firebase Hosting | GCP shops, simple SPA, channels | Releases with rollback or clone | Preview channels with expiry | Rewrites and headers in `firebase.json`; global CDN |
| GCP Cloud Storage + HTTPS LB + Cloud CDN + Cloud Armor | Strict GCP enterprise networking | Versioned prefixes with a URL map | Per-PR path or host | Bucket 404 semantics do not give SPA rewrites `(verify)`; prefer Firebase Hosting or a small Cloud Run/Nginx rewrite layer |
| GCP Cloud Run | SSR or edge functions, containerized web | Revisions with traffic splitting | Tagged revisions | Minimum instances to avoid cold starts |
| Azure Static Web Apps | Azure shops | Environments and staging slots | PR environments | `staticwebapp.config.json` |
| Netlify / Vercel | Teams already invested, very fast DX | Deploy history, instant rollback, promote | Deploy previews | Watch lock-in, build minutes, enterprise controls |
| Nginx on Kubernetes | Air-gapped or on-prem, uniform ops with the backend | Digest-pinned images with a canary | Preview namespaces | §4.6 |

**Default** (§1 D2): the cloud you already run, for governance simplicity.
Cloudflare Workers static assets is the recommended global-edge default when
no constraint exists.

## 3. Cloudflare Workers static assets (§4.3)

`wrangler.jsonc` with `assets.directory`,
`not_found_handling: "single-page-application"`, preview URLs on and
observability on (App. A):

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

Deploy sequence: upload a **version** (`wrangler versions upload`), smoke the
version's preview URL, then deploy gradually (`wrangler versions deploy
<v>@10% <prev>@90%` ... `100%`). Rollback is deploying the previous version to
`100%` (`wrangler rollback`) - `(verify command syntax for your Wrangler
version)`.

API routing: static assets are served directly; `/api/*` is not handled here
(separate API hostname) or is proxied through a Worker with a strict
allowlist. Do not run a Worker on every asset request unless the cost and the
latency are justified - use `run_worker_first` patterns.

Security and operations: WAF managed rules, rate limiting, bot management,
cache rules, TLS 1.3, HSTS, custom domains through IaC (Terraform provider),
and API tokens scoped to the single Worker or zone, stored as environment
secrets (or OIDC where supported).

## 4. AWS: S3 + CloudFront (§4.4)

- **Private S3 bucket** (block public access, encryption, versioning) and
  **CloudFront with Origin Access Control**. No bucket website endpoints.
- **Release layout**: `s3://web/releases/<version>/...`. The active release is
  selected by the CloudFront **origin path** (an IaC apply) or, for an
  instant switch, an edge function reading a **KeyValueStore** entry
  `active_release` `(verify availability and limits)`. Previous releases stay
  for rollback and version skew.
- **CloudFront Function** (viewer-request) for the SPA rewrite: a URI with
  no file extension and no reserved prefix goes to `/index.html`. Do not use
  blanket custom error responses; they hide real 403 and 404 answers.
- **Response headers policy** with the security headers; **cache policies**:
  `assets/*` with a long TTL, `index.html`/`config.json`/`version.json` with
  `no-cache`. Invalidate only the entrypoints on a release.
- WAF (managed rules plus rate limiting), Shield as needed, ACM certificates,
  Route 53 aliases, access logs to S3/CloudWatch, and an OIDC role scoped to
  the bucket prefix and the distribution (App. C).

## 5. GCP and Azure (§4.5)

- **Firebase Hosting**: `firebase.json` with the public dir, the SPA rewrite
  to `/index.html`, headers and cache rules; **preview channels** per PR
  (`hosting:channel:deploy pr-<n> --expires 3d`); the production `deploy`
  creates a release; rollback through a release clone or rollback; CI
  authenticates with Workload Identity Federation (App. D).
- **Cloud Storage + HTTPS Load Balancer + Cloud CDN + Cloud Armor** when org
  policy requires it: backend bucket with CDN, signed headers through the
  load balancer or Cloud Armor. Bucket 404 semantics do not give SPA
  rewrites, so add a lightweight rewrite layer (Cloud Run, Nginx, or Firebase
  Hosting in front) `(verify)`.
- **Cloud Run** for SSR or edge: a container deployed through the backend
  pipeline (signed image, revisions, traffic splitting, minimum instances).
- **Azure Static Web Apps**: `staticwebapp.config.json` for routes, headers
  and the fallback, PR staging environments, managed TLS. Or a Storage static
  website plus Front Door or CDN with WAF for enterprise networking.

## 6. Self-hosted Nginx on Kubernetes (§4.6)

Build an image containing the static bundle on `nginx-unprivileged`
(non-root, read-only filesystem, no shell) with a hardened `nginx.conf` (App.
E):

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

Deploy it like any backend deployable: a signed image by digest, probes, a
PDB, an HPA, a Gateway `HTTPRoute`, a canary through weighted backends, and a
CDN or WAF in front for production. Keep the previous image digests for
rollback, and mount `config.json` from a ConfigMap.

Note the `try_files $uri =404` in the `/assets/` block: the SPA fallback must
never swallow a missing asset.

## 7. Netlify and Vercel (§4.7)

Use their immutable deploys and their instant rollback or promotion, and
**do not rebuild for production** - promote the verified deploy. Enforce the
same headers and CSP, OIDC or scoped tokens, a protected production
environment, build isolation and audit logs, and avoid proprietary runtime
APIs in application code.

## 8. Portable by design (§1 D12, §4)

Host features live in deploy configuration, not in application code. The
application calls its own API through the configured `apiBaseUrl`; it does
not know whether a CDN sits in front of it. That is what makes a host swap a
configuration change instead of a rewrite.
