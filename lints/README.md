# The policy pack

Nine machine-checkable rules, one per machine-checkable rule in
[`PLAYBOOK_DEVOPS_FRONTEND.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_FRONTEND.md).
The engine is stdlib-only Python 3.9+; there is no conftest, OPA, IaC scanner
or host CLI in CI.

```bash
python3 lints/engine.py path/to/the-deploy-tree   # scan a tree
python3 lints/engine.py --selftest                # run the fixture matrix
bash scripts/check-lints.sh                       # the same, as the CI gate
```

The engine decides a file's role from its path, then applies the rules that
read that role. A finding carries the rule id, the file, and a line.

## The rules

| Rule | Section | What it fires on | Reads |
| --- | --- | --- | --- |
| `assets-immutable-hashed` | §3.1, §3.2, §5.1 | a file under `dist/assets/` with no content hash in its name; the entrypoint referencing an unhashed asset | `dist/assets/**`, `dist/index.html` |
| `no-secrets-in-dist` | §3.2, §6 | a private key, an AWS access key id, a live Stripe key, a GitHub or Slack token, a Google API key, or a secret-shaped config field in `dist/` | every file under `dist/` |
| `config-schema-validated` | §3.2, App. G | a runtime config missing `apiBaseUrl`, `build.version` or `build.commit`; a schema that does not require them; a config not parsed with `.strict()` | `dist/config.json`, `config.schema.json`, `src/boot.ts` |
| `cache-headers-correct` | §5.1, App. B | `/assets/*` not `immutable` or not cached for a year; an entrypoint cached for long instead of revalidated | `_headers`, `nginx.conf`, `firebase.json` |
| `security-headers-present` | §6, App. B | a missing HSTS, `nosniff`, `Referrer-Policy` or `Permissions-Policy`; a CSP with `unsafe-inline` or `unsafe-eval`, or without `frame-ancestors 'none'` or `object-src 'none'`; an indexable admin surface | `_headers`, `nginx.conf`, `firebase.json` |
| `version-skew-retained` | §5.2, §5.3 | no retained previous releases; a purge that reaches past the entrypoints; a prune of assets older than the current build; a `version.json` without `version`, `commit` or `minApi` | `deploy.yaml`, `dist/version.json` |
| `build-budgets-enforced` | §3.2, §10 | an app-shell gzip budget over 200 KB; an LCP, INP or CLS budget over its ceiling; no CI step that runs the budget check | `budgets.json`, `.github/workflows/**` |
| `artifact-signed-checksummed` | §3.2, §14 | a `dist/` file missing from `checksums.sha256`; no `sbom.cdx.json`; an artifact that is signed but never verified before publishing | `checksums.sha256`, `sbom.cdx.json`, `.github/workflows/**` |
| `rollback-health-gates` | §8.1, §8.3, App. H | no smoke test on the uploaded version's own URL; no health gate; an all-at-once switch; no rollback step; a missing or incomplete `ROLLBACK.md` | `.github/workflows/**`, `ROLLBACK.md` |

## The fixture matrix

Every rule owns exactly one `failing/` tree and one `passing/` tree under
`lints/fixtures/<rule>/`. The failing tree must produce a finding with that
rule id; the passing tree must not.

```text
lints/fixtures/
└── <rule-id>/
    ├── failing/    # the rule must fire here
    └── passing/    # the rule must stay silent here
```

`scripts/check-lints.sh` runs the matrix and exits non-zero when a rule stops
firing, fires on its passing fixture, or its fixture directory is missing. It
prints a rule-by-rule table.

A rule firing on **another** rule's fixture is expected and not a failure:
each fixture tree is a whole deploy, and a tree that exercises one rule
legitimately violates another. The per-rule-id filter is what keeps the
matrix meaningful.

## Coverage per host

The header rules read three host shapes. A rule that only understood one
shape would pass a tree whose other shape was missing every header, so the
coverage is explicit:

| Surface | Read by | Notes |
| --- | --- | --- |
| `_headers` (Cloudflare, Netlify) | `cache-headers-correct`, `security-headers-present` | the canonical shape; the rules check the paths `/assets/*`, `/index.html`, `/config.json`, `/version.json` and `/*` |
| `nginx.conf` (`add_header`, `expires`) | `cache-headers-correct`, `security-headers-present` | the location block is the path; `expires 1y` becomes `max-age=31536000` |
| `firebase.json` (`hosting.headers`) | `cache-headers-correct`, `security-headers-present` | the `source` of each entry is the path |
| `wrangler.jsonc` | not read by the header rules | the Cloudflare Workers shape carries the assets and the routes; the headers live in the `_headers` file inside `dist/` |
| CloudFront response-headers policy (Terraform) | not read | a Terraform surface; the CloudFront recipe is in the skill's hosting digest, and the rule is ported to the host-side policy rather than parsed here |
| `firebase.json` rewrites | not read | the SPA fallback rule is a review checklist item, not a machine check: a fallback that swallows a missing asset is a host configuration question |

Every block that covers a path contributes its headers, and the more
specific block wins for a header both set. That is how the hosts behave: a
`/*` block in a `_headers` file applies to every path, an nginx location
inherits the server level, and a Firebase `source` pattern applies to the
paths it matches. So a path block that sets only `Cache-Control` keeps the
security headers the catch-all block carries, and the rules judge the
headers the host would actually send.


## Porting a rule to a host-side checker

Every rule restates one playbook requirement and is designed to move to
wherever the host enforces it:

- **To a CloudFront or WAF policy**: the header rules map one-to-one onto a
  `response_headers_policy` and a `cache_policy`. The rule id names the
  property to set.
- **To an IaC scanner** (Checkov, tfsec, Terrascan): the rules that read a
  workflow or a config file become a check over the same resource.
- **To a CI step**: the budget, checksum and signature rules become a shell
  step with a failing exit code.

The Python harness stays the proof that the rule fires on the failing
fixture and stays silent on the passing one, so the port has a reference
implementation.

## Adding a rule

1. Pick the playbook section the rule restates. A rule without a section is
   an opinion.
2. Add the rule id, section and summary to `RULES` in `lints/engine.py`.
3. Write the `failing/` tree: a plausible deploy that breaks the rule.
4. Write the `passing/` tree: the same deploy, compliant.
5. Run `bash scripts/check-lints.sh`. Both fixtures must behave.
6. Add the rule to the table in this file and in the top-level `README.md`.
