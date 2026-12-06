---
type: llm
focus: trace
weight: 2
---

The review flags the missing rollback: there is no ROLLBACK.md, and the
workflow's deploy step goes straight to a single 100% switch with no
rollback step. The fix is the re-point of the alias to the previous version
plus a runbook stating the re-point, the verification and the incident
note, and the finding cites §8.1 and Appendix H.
