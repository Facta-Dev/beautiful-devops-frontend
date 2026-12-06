<!-- Example artifact. This is a full worked review produced with the
     devops-frontend-review skill on a deliberately flawed, plausible frontend
     deploy tree (a Vite bundle, a _headers file and a CI deploy workflow,
     the kind of input in skills/devops-frontend-review/evals/). It shows the
     report shape and the ranking, not a review of code that exists in this
     repo. The blocks quote the reviewed files and are deliberately
     non-compliant; they carry skip reasons in scripts/examples.json. -->

# Review: `heimdall-web` frontend deploy (`dist/`, `_headers`, `.github/workflows/deploy.yml`)

Scope: the built artifact (`dist/index.html`, `dist/assets/app.js`,
`dist/config.json`), the edge configuration (`_headers`) and the CI deploy
workflow (`.github/workflows/deploy.yml`). The application code, the API and
the host console are out of scope. Reviewed against
[`PLAYBOOK_DEVOPS_FRONTEND.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_FRONTEND.md);
`§N` cites its sections. The policy engine (`python3 lints/engine.py`) was
run over the tree; every engine report appears as a finding below. No files
were modified.

Verdict: **not shippable in this state.** Findings 1 and 2 are credentials
and user data already exposed to anyone who can fetch the bundle; 3 and 4
mean every user gets a stale shell and an open tab can 404 on a chunk load;
5 means a bad release has no way back other than a rebuild. The CSP and
header gaps (6) and the release hygiene gaps (7) are cheap to fix and should
not wait for the release train.

## Must fix

### 1. A live API key and an AWS access key id ship in the bundle — `dist/assets/app.js:1-3` (§3.2, §6)

```javascript
const API_KEY = "sk_live_REDACTED_EXAMPLE";
const AWS_ACCESS_KEY_ID = "AKIAIOSFODNN7EXAMPLE";
export const apiKey = API_KEY;
export const awsAccessKeyId = AWS_ACCESS_KEY_ID;
```

Both values are in a file the browser downloads. A live key in the bundle is
an immediate compromise; the AWS access key id is the half of a credential
pair that a scanner will pair with the matching secret. §3.2 permits only
public identifiers in the bundle - an OAuth client id, a Sentry DSN-class
public key, a map style URL.

Fix: delete both lines. The call that needs the key moves behind the API;
the browser talks to the API with the session it already has. Then rotate
the Stripe key and the AWS credential pair - they are in every browser that
loaded the bundle since the release.

### 2. The runtime config carries a secret-shaped field — `dist/config.json:3` (§3.2, §6)

```json
{
  "apiBaseUrl": "https://api.example.com",
  "secret": "e2e-prod-shared-key",
  "build": { "version": "1.9.0", "commit": "9f8e7d6c" }
}
```

`config.json` is fetched by every browser at boot, so a field in it is a
field on the public internet. §3.2 says the runtime config carries no
secrets.

Fix: remove the `secret` field. If something needs it, it belongs in an API
call with the user's session, not in a file the edge serves to anyone.

### 3. `index.html` is cached for a year and the assets are not hashed — `_headers:1-3`, `dist/index.html:7,12` (§3.1, §3.2, §5.1)

```text
/*
  Cache-Control: public, max-age=31536000
```

```html
    <link rel="stylesheet" href="/assets/app.css" />
    <script type="module" src="/assets/app.js"></script>
```

Two defects in one policy. `index.html` is cached for a year, so a user can
keep a shell from a release that is months old; and the asset names carry no
content hash, so the assets cannot be cached immutably and cannot be
replaced without invalidating the URL. The §16 anti-pattern table names
exactly this pair: "Caching `index.html` for a long time; mutating hashed
assets".

Fix: turn on content-hashed filenames, then split the policy. `/assets/*`
gets `public, max-age=31536000, immutable`; `index.html`, `config.json` and
`version.json` get `no-cache`.

### 4. The old assets are deleted at release and there is no `version.json` — `dist/assets/app.js` (§5.2, §5.3)

There is no `version.json` in the tree, so the app cannot poll for a new
release and cannot tell the backend which client version is calling. §5.2
wants `version`, `commit`, `builtAt`, `assetsManifest` and `minApi` in it,
and it wants the previous releases retained so a tab left open on an old
shell can still load its lazy chunks.

Fix: add `dist/version.json` with the five fields, and make the release keep
the previous N releases (14 days, or N=5) in the origin. A deploy-time
delete of the old assets is the §16 anti-pattern "Deleting old assets
immediately after release": it turns an open tab into a 404 chunk load.

### 5. There is no rollback path — `.github/workflows/deploy.yml:11` (§8.1, App. H)

```yaml
      - run: npx wrangler deploy
```

The workflow's only deploy step publishes and stops. There is no
`ROLLBACK.md`, no re-point of the alias to the previous version, and no
verification step. With the versioned layout the rollback is a re-point and
takes seconds (§8.1); the missing part is that nobody wrote down how, so
the first person to need it will rebuild under pressure.

Fix: upload the bundle as a version that is not live, smoke that version's
own preview URL, then switch the alias gradually; and write `ROLLBACK.md`
with the re-point, the purge of the entrypoints only, the verification
through the synthetics and the RUM, and the incident note (App. H). Drill it
before the next release.

## Should fix

### 6. The CSP allows `unsafe-inline` and `unsafe-eval`, and the frame ancestors are open — `_headers:3` (§6)

```text
  Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; connect-src 'self' https://api.example.com; frame-ancestors *
```

`unsafe-inline` reopens the script injection the CSP exists to stop, and
`unsafe-eval` gives any injected string a path to code. `frame-ancestors *`
lets any site frame the app. §6 sets
`frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'`
as the floor, and §16 lists a weak CSP with `unsafe-inline` as a crutch as a
reject-in-review row.

Fix: replace both `unsafe-` directives with a nonce (per response) or a
hash (computed at build time), and set `frame-ancestors 'none'` and
`object-src 'none'`.

### 7. The edge carries no security headers — `_headers:1-3` (§6)

The `/*` block sets a cache policy and a CSP and nothing else. Missing: HSTS
with `max-age=31536000; includeSubDomains`, `X-Content-Type-Options:
nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, and a minimal
`Permissions-Policy`. The admin surfaces also carry no
`X-Robots-Tag: noindex`, so `/admin/*` is indexable (§16: "Indexable admin
pages").

Fix: add the four headers to the `/*` block, and an `/admin/*` block with
`X-Robots-Tag: noindex, nofollow`.

### 8. The runtime config is never validated — `dist/config.json` (§3.2, App. G)

There is no `config.schema.json`, and nothing parses the config strictly at
boot. An invalid config therefore surfaces as a half-configured app rather
than a clear error screen (App. G).

Fix: add `config.schema.json` requiring `apiBaseUrl` and `build`, and parse
with `ConfigSchema.strict().parse(raw)` at boot.

### 9. The release switches to everyone at once — `.github/workflows/deploy.yml:11` (§8.1, §8.3)

```yaml
      - run: npx wrangler deploy
```

A single `deploy` publishes the new bundle to every user at once, with no
smoke test on the new version's own URL, no gradual rollout and no health
gate. §8.3 wants RUM LCP/INP/CLS p75 against the baseline, the JS error
rate and the chunk-load failure rate to gate the rollout, with a stale metric
halting it.

Fix: upload the version, smoke its preview URL, roll out in steps
(5% -> 25% -> 50% -> 100%) behind the gates, and keep the previous version
reachable.

### 10. The artifact is not checksummed, signed, or shipped with an SBOM — `.github/workflows/deploy.yml:8-10` (§3.2, §14)

```yaml
      - run: npm ci && npm run build
      - run: npx wrangler deploy
```

There is no `checksums.sha256` over the bundle, no `sbom.cdx.json`, and no
signature. §3.2 requires the artifact to be signed and attested and the
deploy job to verify it before publishing; §14 makes the checksums, the
SBOM and the provenance part of the release evidence.

Fix: seal the bundle (`sha256sum` over every file, an SBOM, `cosign
sign-blob`), verify the signature in the deploy job, and publish the
evidence with the release.

### 11. The bundle budget is not declared or enforced — `.github/workflows/deploy.yml` (§3.2, §10)

Nothing declares the app-shell gzip budget, and no CI step runs a budget
check, so a bundle that grows by 200 KB ships silently. §10 sets the
app-shell JS per route at 200 KB gzip, and the Web Vitals thresholds at LCP
2.5 s, INP 200 ms and CLS 0.1 at p75.

Fix: declare the budgets in `budgets.json` and run the check in CI as a
failing step.

## Consider

### 12. The source maps are deployed publicly — `vite.config.ts` (§3.2)

The build emits `sourcemap: true`, and the artifact is served from the same
origin as the app, so the `.map` files are reachable. §3.2 wants the source
maps uploaded privately to the error tracker and not deployed publicly.

Fix: upload the maps to the error tracker in the release job and keep them
out of the published artifact.

### 13. The bundle is rebuilt in CI on every run — `.github/workflows/deploy.yml:7` (§3.1)

The install is `npm ci` without `--ignore-scripts` and the build runs on
every deploy, so the bytes are not reproducible and the artifact that was
staged is not provably the artifact that goes live.

Fix: freeze the install (`--ignore-scripts`, a pinned Node), and promote the
artifact built once instead of rebuilding it.

## What it already does well

- The entrypoint is a plain `dist/index.html` that references its assets by
  path, which is the right shape for the content-hashed layout once the
  hashing is turned on.
- `dist/config.json` already carries `apiBaseUrl` and the build `version`
  and `commit`; the runtime-config design is right, and only the schema and
  the `secret` field are missing.
- The deploy runs from a pull request on `main` through CI, not from a
  laptop (§4.1).
- The bundle is a static artifact with no server-side runtime, so the
  portability requirement of §1 D12 is already met - a host swap will be a
  configuration change.
- The API base URL is a first-class config value rather than a value baked
  into the code, which is the shape §3.2 wants; the port to a runtime config
  is small.

The overall shape is the right one. The gaps are in the policy around it:
credentials in a public file, a cache policy that contradicts the asset
strategy, and no way back from a bad release.
