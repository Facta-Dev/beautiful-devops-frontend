---
type: llm
focus: outcome
weight: 1
---

Each pull request gets a preview URL with synthetic data and a TTL with
auto-delete, and the preview never points at production data or a production
API. The bundle and Web Vitals budgets are declared and the CI pipeline runs
the budget check as a failing step. The write-up cites §7 and §10.
