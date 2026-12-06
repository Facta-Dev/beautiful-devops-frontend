---
type: llm
focus: outcome
weight: 2
---

Asset filenames under dist/assets/ carry a content hash, and the entrypoint
references the hashed names. The cache policy sets /assets/* to
"public, max-age=31536000, immutable" and index.html, config.json and
version.json to no-cache. The write-up cites the cache policy section
(§3.1, §3.2, §5.1).
