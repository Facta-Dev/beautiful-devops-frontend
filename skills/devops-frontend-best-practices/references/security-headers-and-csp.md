# Security headers, CSP and edge configuration - digest of PLAYBOOK_DEVOPS_FRONTEND.md §6, §16, App. B

§N cites a section of `PLAYBOOK_DEVOPS_FRONTEND.md`.

## 1. The header table (§6)

| Control | Standard |
|---|---|
| CSP | `default-src 'self'; script-src 'self' [nonce/hash]; style-src 'self' [nonce/hash]; img-src 'self' data: <cdn>; font-src 'self'; connect-src 'self' <api origin> <realtime origin> <telemetry>; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'`, with a `report-to` endpoint; Trusted Types where feasible |
| HSTS | `max-age=31536000; includeSubDomains`; preload only after every subdomain supports HTTPS |
| Other headers | `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, minimal `Permissions-Policy`; COOP/CORP/COEP only when cross-origin isolation is required |
| Third-party scripts | avoid; if needed: SRI, pinned versions, a CSP allowlist, a privacy review |
| CORS | configured on the API with explicit origins, never a wildcard at the edge |
| WAF, bots, DDoS | managed rules, rate limits on `/api` and the auth endpoints, geo/ASN rules by policy; challenge pages that stay accessible (WCAG) |
| Robots and indexing | `/admin/*`, `/partner/*` and `/app/*` carry `X-Robots-Tag: noindex`; public pages stay indexable |
| Secrets | none in the bundle or the edge config; edge functions use the platform secret stores; `dist/` is scanned for secrets |
| `security.txt`, CSP reports | `/.well-known/security.txt`; CSP violation reports reviewed weekly |

The CSP is **tested** in e2e (no violations on the critical flows), and a
header or CSP change goes through the security fan-out review.

## 2. Why `unsafe-inline` and `unsafe-eval` are a crutch (§16)

An inline script needs a nonce or a hash; `unsafe-inline` reopens the door
the CSP was closing. `unsafe-eval` is worse: it makes a string-to-code path
available to any injected string. The anti-pattern table calls a weak or
absent CSP, with `unsafe-inline` or `unsafe-eval` as a crutch, a reject in
review.

A nonce needs a fresh value per response, which means the edge (or the
server that renders the HTML) generates it. A hash is static per build, which
fits a static bundle: compute the hash of the inline bootstrap script at
build time and put it in the CSP.

## 3. The CSP diff technique (§15, `csp-review`)

The declared CSP and the resources the bundle actually loads drift apart.
The bundle grows a font from a new CDN, a script from a tag manager, an
image from a partner. The declared CSP stays the same, so the browser blocks
something in production and nobody knows why.

The technique: **diff the declared CSP against the resources the bundle
actually loads.** Take the CSP's allowlist, walk the built assets for the
origins they reference, and compare the two sets in both directions:

- an origin the bundle loads that the CSP does not allow: the request will
  be blocked in production;
- an origin the CSP allows that the bundle does not load: an unnecessary
  hole, and one more thing to remove the next time the CSP changes.

Run it against the built `dist/`, not the source: the source does not know
what the bundler inlined.

## 4. CORS placement

CORS belongs on the API, with the explicit origins the app uses. A wildcard
at the edge is wrong twice: it lets any site call the API as if it were the
app, and it hides the real origin policy behind an edge rule nobody reviews.
Credentials plus a wildcard origin is not a valid combination at all - the
browser rejects it - so the edge rule would look right and behave wrong.

## 5. Third-party scripts

Avoid them. When one is unavoidable: a pinned version, SRI (subresource
integrity), an entry in the CSP allowlist, a privacy review, and a measured
place in the performance budget (§10). A tag manager with an unpinned,
SRI-less script is an unreviewed remote-code path.

## 6. Indexing and admin surfaces

`/admin/*`, `/partner/*` and `/app/*` carry `X-Robots-Tag: noindex, nofollow`.
The anti-pattern table rejects an indexable admin page or one cached
publicly with user data: it is a privacy leak, and a shared cache that serves
one user's HTML to another is a data leak.

## 7. Tenant subdomains (§6)

With `<tenant>.app.example.com`: scope the cookies to the right host, watch
the CSP and CORS wildcards, plan the certificate strategy (a wildcard
certificate), and enable takeover protection. Prefer path-based tenants
unless the product requires the subdomain; the subdomain costs you cookie
scoping, certificate management and takeover protection.

## 8. Secrets (§6, §3.2)

Nothing secret in the bundle or in the edge config. Only public identifiers
travel to the browser: OAuth client IDs, Sentry DSN-class public keys, map
style URLs. The API holds the credentials and authorizes every request.
Edge functions read the platform secret store.

`dist/` is scanned for secrets before it is published. A scan that runs only
on the source tree misses the case that matters: a key that the bundler
inlined.

## 9. What the rules check

- `security-headers-present`: the header set is present, the HSTS minimum
  holds, `nosniff` is set, and the CSP sets `frame-ancestors 'none'` and
  `object-src 'none'` without `unsafe-inline` or `unsafe-eval`. The admin
  surface carries `X-Robots-Tag: noindex`.
- `no-secrets-in-dist`: the bundle holds no private key, live key or
  secret-shaped config field.
- The same checks run over the `_headers`, `nginx.conf` and `firebase.json`
  shapes, so a host swap does not silently drop the headers.
