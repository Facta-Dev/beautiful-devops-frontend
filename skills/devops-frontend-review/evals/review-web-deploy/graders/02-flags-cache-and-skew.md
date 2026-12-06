---
type: llm
focus: trace
weight: 2
---

The review flags the year-long cache on index.html and the unhashed asset
names, and explains the consequence - a stale shell for every user and a
404 chunk load for a tab left open on the old release. It gives the fix as
the /assets/* immutable policy and no-cache on the entrypoints, and cites
§3.1, §3.2 and §5.1.
