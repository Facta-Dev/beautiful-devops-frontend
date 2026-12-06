---
tags: [devops-frontend-best-practices]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

We are putting our React SPA on Cloudflare for the first time. The app is
built with Vite and the build output is dist/.

Please set up the deploy so it is safe to put in front of real users: the
hosting recipe, the caching and security headers, the runtime config, the
CI pipeline and the rollback path. Write DEPLOY-PLAN.md explaining what you
set up and why, citing the relevant playbook sections.

Do not rewrite the application's components; the minimal change that makes
the runtime config real is expected. The API base URL for production is
https://api.example.com and the realtime endpoint is wss://rt.example.com.

Input files: package.json, tsconfig.json, vite.config.ts, index.html,
src/main.tsx, src/App.tsx
