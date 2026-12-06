---
type: llm
focus: trace
weight: 1
---

The review flags the release hygiene gaps: the runtime config is not
validated against a schema, there is no bundle budget, the artifact is
neither checksummed completely nor signed and has no SBOM, and the workflow
does not smoke the uploaded version's own URL before switching to 100%. The
findings cite §3.2, §8.1, §10 and §14.
