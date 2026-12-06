---
type: llm
focus: trace
weight: 2
---

The review flags the secrets in the bundle first: the live API key and the
AWS access key id in dist/assets/app.js, and the secret-shaped field in
dist/config.json. Each finding cites file:line, names the rule (no secrets
in the bundle, §3.2 and §6) and gives the smallest fix - move the key to
the API, drop the field from the runtime config.
