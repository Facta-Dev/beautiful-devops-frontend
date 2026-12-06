# Caching, versioning and version skew - digest of PLAYBOOK_DEVOPS_FRONTEND.md §5, App. B

§N cites a section of `PLAYBOOK_DEVOPS_FRONTEND.md`.

## 1. The cache policy per path (§5.1)

| Path | `Cache-Control` | Notes |
|---|---|---|
| `/assets/*` (hashed) | `public, max-age=31536000, immutable` | Never mutate; a new build means new hashes |
| `/index.html`, `/config.json`, `/version.json` | `no-cache` (or `max-age=0, must-revalidate`) plus `ETag` | Revalidated on each navigation; small |
| Fonts and images (hashed) | long, immutable | Preload the critical fonts; subset them |
| `/.well-known/*`, `robots.txt` | short TTL (about 1 h) | |
| HTML for authenticated SSR pages | `private, no-store` | Never shared-cache user-specific HTML |

Compression: Brotli (and zstd where supported) for text; HTTP/2 and HTTP/3
enabled. `stale-while-revalidate` only for non-critical JSON served from the
edge.

The two halves matter together. The assets are immutable, so they can be
cached for a year. The entrypoint is mutable, so it must be revalidated. A
long-lived cache on `index.html` gives users a stale shell; a mutable asset
breaks the promise the hashed name makes.

## 2. The canonical `_headers` shape (App. B)

Cloudflare and Netlify read this file from the site root; other hosts use
their native equivalent. The pack's `cache-headers-correct` and
`security-headers-present` rules check this exact shape.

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

The same policy in the other host shapes:

- **Firebase Hosting** (`firebase.json`): a `hosting.headers` array, one entry
  per source pattern, each with a `headers` array of `key`/`value` pairs.
- **Cloudflare Workers** (`wrangler.jsonc`): the `_headers` file inside
  `dist/`; the JSONC file itself carries the assets and routes.
- **CloudFront**: a `response_headers_policy` for the security headers and
  two cache policies (`assets/*` immutable, entrypoints revalidate).
- **Nginx**: `expires 1y; add_header Cache-Control "public, immutable";` in
  the `/assets/` location, and `add_header Cache-Control "no-cache";` on the
  entrypoint locations.

## 3. Retention and version skew (§5.2)

- **Retain the assets of the previous N releases** (14 days, or N=5) in the
  origin. A tab left open on an old shell can still load its lazy chunks.
  Clean up afterwards with a lifecycle rule, not with a deploy-time delete.
- The app **polls `/version.json`** at a low frequency (on focus or
  visibility) and shows a **non-blocking "new version available - refresh"**
  prompt. A critical update can force a refresh through `minApi` or remote
  config.
- **Chunk-load error recovery**: on a dynamic import failure, reload once,
  guarded against a loop, and report the failure to RUM. The chunk-load
  failure rate is a health gate (§8.3), so a broken chunk halts the rollout.
- **API compatibility**: backend changes are additive inside `/api/v1`; a
  breaking change gets `v2` plus a deprecation window. Clients send
  `X-Client: web/<version>`, and the backend may answer `upgrade-required`,
  which the shell shows as an update screen.

`version.json` is what makes this work, and it is a release contract, not a
debug file:

```json
{
  "version": "1.9.0",
  "commit": "9f8e7d6c",
  "builtAt": "2026-11-19T10:00:00Z",
  "assetsManifest": "assets-manifest.json",
  "minApi": "v1"
}
```

`minApi` is the floor: a client older than the floor is told to update
rather than to retry forever.

## 4. Purging (§5.3)

A release invalidates **only the entrypoints**: `/index.html`,
`/config.json`, `/version.json`. Never a wildcard purge - a wildcard purge
evicts the immutable assets, which are the ones that were cheapest to serve.

For Cloudflare, use cache rules or a purge by URL or tag. Track the cache hit
ratio and the origin load: a falling hit ratio after a release usually means
the entrypoint purge reached further than it should.

## 5. Service workers (§5.4)

Avoid them unless the product needs offline or PWA features. If used:

- narrow scope, versioned with the release;
- never cache an API response that carries authentication;
- an **unregister kill switch** driven by remote config;
- a tested update flow.

A stale service worker is a classic outage source: it serves an old shell
from a cache nobody can reach to invalidate.

## 6. What the rules check

The pack's lint engine reads these surfaces:

- `cache-headers-correct`: the `/assets/*` block must be immutable and cached
  for a year; `/index.html`, `/config.json` and `/version.json` must be
  revalidated.
- `security-headers-present`: the same files, for the header table.
- `version-skew-retained`: `deploy.yaml` (retention of the previous releases,
  a purge that touches the entrypoints only, no pruning of assets older than
  the current build) and `version.json` (version, commit, minApi).
- `assets-immutable-hashed`: the names under `dist/assets/` carry a content
  hash, and the entrypoint references the hashed names.
