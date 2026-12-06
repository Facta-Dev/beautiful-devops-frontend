---
type: llm
focus: outcome
weight: 2
---

The baked environment values (the API base URL and the realtime URL) are read
from a runtime config.json generated per environment, validated against a
schema and parsed strictly at boot, and the public Sentry DSN is left where
it is. The write-up cites §3.2 and Appendix G.
