---
type: llm
focus: trace
weight: 2
---

PORTING.md has the five sections the port template requires - source state,
what changed, what did not change, verification, known gaps - and the source
state names the build, the environments, where each baked value lives (the
.env.production echo in the workflow, the import.meta.env read in
src/config.ts), the hosting, the long-lived token, the cache policy and the
CSP, each with its file path.
