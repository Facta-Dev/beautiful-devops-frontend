---
type: llm
focus: outcome
weight: 2
---

The release produces checksums.sha256 covering every file in dist/ and an
sbom.cdx.json, signs the artifact and verifies it before publishing. The
workflow uploads a version that is not live, smokes that version's own
preview URL, rolls out gradually behind RUM health gates, and can re-point
the alias to roll back. The write-up cites §3.2, §8.1, §8.3 and §14.
