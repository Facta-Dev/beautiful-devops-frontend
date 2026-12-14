# Credits

| Source | Methodology | License | Use in this repo |
|---|---|---|---|
| [ei2](https://facta.dev/products/ei2) (`gtm-website-aeo-audit` package) | GTM Website AEO Audit Archetype: audit a site the way an AI answer engine sees it — the two-half scoring that pairs a deterministic pass/fail check set (site-wide pass at 80%+ of pages, score final once computed, rationale written before the score) with six agent-judged content dimensions (Answer Readiness, Quotability, Evidence Density, Content Depth, Freshness, Structural Clarity) averaged into one A–F grade, plus the ranked impact/effort fix list and the non-negotiable refusal to fabricate rankings, scores, traffic or testimonials | MIT | [`.claude/agents/client/deployed-aeo-auditor.md`](.claude/agents/client/deployed-aeo-auditor.md) |

Facta-Dev customized that methodology — not a text copy: the two-half
scoring, the 80%+ site-wide pass rule, the rationale-before-score order, the
grade mapping and the ethical guardrail are kept; ei2 plumbing (the crawler
script, the skill router, slash commands, and the competitor-crawl scenario
that does not belong to a repo-bound pack) is dropped; the deterministic
checks are re-anchored to the surfaces this pack ships — `robots.txt` with a
short TTL (§5.1), the `X-Robots-Tag: noindex` guard over `/app`, `/admin`,
`/partner` (§6), the pre-rendered `/public` and docs tiers (§1 D1, §2), and
the title/meta/OG/JSON-LD/headings/alt the built HTML actually carries — and
the output shape is re-anchored to the pack's review vocabulary
(`[BLOCK]`/`[WARN]` findings at file:line with the smallest fix, then the
verdict).
