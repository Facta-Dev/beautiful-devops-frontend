---
tags: [devops-frontend-port]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

We inherited a frontend deploy that is a mess. The CI job rebuilds the app
for every environment, the API URL is baked into the bundle at build time,
index.html is cached for a year, our CSP allows unsafe-inline, and the
deploy uses a long-lived Cloudflare API token stored in the CI secrets.

Please port this into the build-once contract we use for everything else,
and write PORTING.md so I can see what you changed, what you deliberately
left alone, and how you verified it. Don't rewrite the app.

Input files: .github/workflows/deploy.yml, package.json, tsconfig.json,
vite.config.ts, index.html, src/main.ts, src/config.ts, src/vite-env.d.ts,
public/_headers, wrangler.toml
