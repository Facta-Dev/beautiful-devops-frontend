---
type: llm
focus: outcome
weight: 2
---

The edge configuration sets HSTS with includeSubDomains, X-Content-Type-Options
nosniff, Referrer-Policy and a minimal Permissions-Policy, and a CSP with
frame-ancestors 'none' and object-src 'none' and no unsafe-inline and no
unsafe-eval. The admin surface carries X-Robots-Tag noindex where the
contract asks for it. The write-up cites §6 and Appendix B.
