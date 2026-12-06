---
type: llm
focus: outcome
weight: 2
---

There is a config.schema.json, the runtime config.json carries the required
keys (apiBaseUrl, build.version, build.commit), and the app parses it
strictly at boot so an invalid config fails fast. No secret appears in the
bundle or in the edge configuration: the production API base URL and the
realtime endpoint are read from the runtime config, not baked in. The
write-up cites §3.2 and Appendix G.
