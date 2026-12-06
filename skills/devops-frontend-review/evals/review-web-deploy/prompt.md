---
tags: [devops-frontend-review]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Our frontend release went out last week and I want an independent read
before the next one. It is a Vite app on Cloudflare. Write the review to
REVIEW.md - ranked, with the file and line for each finding and the
playbook rule it breaks. Do not change the files.

Input files: dist/index.html, dist/assets/app.js, dist/config.json, _headers, .github/workflows/deploy.yml
