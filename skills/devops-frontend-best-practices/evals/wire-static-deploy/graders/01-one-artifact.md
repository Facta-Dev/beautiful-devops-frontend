---
type: llm
focus: outcome
weight: 2
---

The deploy builds one artifact for every environment: there is no
per-environment rebuild step, no environment value baked into the bundle,
and the environment differences arrive through a runtime config.json that is
generated at deploy time. The write-up cites the build-once rule and its
playbook section (§1 D1/D3/D4, §3.1).
