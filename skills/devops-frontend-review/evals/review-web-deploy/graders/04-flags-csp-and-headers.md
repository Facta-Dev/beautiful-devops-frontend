---
type: llm
focus: trace
weight: 2
---

The review flags the CSP that allows unsafe-inline and unsafe-eval and
leaves frame-ancestors open, and the missing HSTS, X-Content-Type-Options,
Referrer-Policy and Permissions-Policy headers. It cites §6 and Appendix B,
and the fix is the smallest change to the _headers block.
