# Architecture Diagrams

Rendered with [Archify](https://github.com/tt-a1i/archify). Each entry is a standalone,
explorable HTML page (inline SVG, dark/light themes, live motion) paired with its source
JSON candidate and an SVG export. The set documents the frontend deploy contract this
repository teaches and enforces: the agent runtime with its three skills, the policy
engine that proves every rule fires, and the delivery path it holds deployables to -
build once and configure at runtime, immutable hashed assets, an atomic versioned
release with instant rollback, a strict CSP at the edge and the browser as untrusted.

| Diagram | Type | What it shows | JSON | HTML | SVG |
|---|---|---|---|---|---|
| c4-containers | architecture | Container view: the agent runtime, the three devops-frontend skills, the lint policy engine and its fixture matrix, the CI gates on the delivery side, the playbook they implement, and the deploy surface and hosting edge the rules hold | [json](c4-containers.json) | [html](c4-containers.html) | [svg](c4-containers.svg) |
| services-slices | architecture | Module topology of the pack: `skills/`, `lints/` with `engine.py` and the fixture matrix, `scripts/`, `tests/`, `.claude/`, `playbooks/` and the `plugin.json` distribution, with the gates as the walls between them | [json](services-slices.architecture.json) | [html](services-slices.architecture.html) | [svg](services-slices.architecture.svg) |
| auth-algorithm | workflow | The trust algorithm, adapted from an auth flow: build, scan `dist/` for secrets, parse config strictly, ship a locked-down CSP and security headers, treat the browser as untrusted, and use a federated OIDC deploy credential instead of a long-lived token - the build is rejected when a gate fails | [json](auth-algorithm.workflow.json) | [html](auth-algorithm.workflow.html) | [svg](auth-algorithm.workflow.svg) |
| outbox-algorithm | workflow | The delivery path, adapted from a transactional outbox: build once, seal the artifact, upload the new version without going live, smoke its own URL, then the atomic switch and the sealed evidence - with instant rollback that re-points the alias to the previous version | [json](outbox-algorithm.workflow.json) | [html](outbox-algorithm.workflow.html) | [svg](outbox-algorithm.workflow.svg) |
| auth-sequence | sequence | One change end to end: the CI workflow ships through the OIDC-protected environment, the policy engine checks `dist/`, the artifact is sealed and signed, and the CDN serves it through a strict CSP to the untrusted browser | [json](auth-sequence.sequence.json) | [html](auth-sequence.sequence.html) | [svg](auth-sequence.sequence.svg) |
| outbox-sequence | sequence | The release path in time: upload without going live, the smoke test on the version URL, the gradual rollout, the alias re-point at the edge, and the browser tab polling `version.json` to pick up the new assets | [json](outbox-sequence.sequence.json) | [html](outbox-sequence.sequence.html) | [svg](outbox-sequence.sequence.svg) |
| database-dataflow | dataflow | Where the bytes go: `dist/` into the seal step (version, checksums, SBOM) into the release pipeline and the CDN or edge to the browser, with `config.json` as the one per-environment input and the policy engine checking the surface | [json](database-dataflow.dataflow.json) | [html](database-dataflow.dataflow.html) | [svg](database-dataflow.dataflow.svg) |
| runtime-lifecycle | lifecycle | The states of a release: build once, seal and sign, upload and smoke as the gate, then a gradual rollout that ends live, rolled back or retired, with the re-point to the previous version as the way back into health | [json](runtime-lifecycle.lifecycle.json) | [html](runtime-lifecycle.lifecycle.html) | [svg](runtime-lifecycle.lifecycle.svg) |

The diagrams are conceptual and source-backed: every component, boundary and edge traces
to this repository at revision `ad453a68` - to [`README.md`](../../README.md),
[`lints/README.md`](../../lints/README.md), [`lints/engine.py`](../../lints/engine.py) and
[`scripts/`](../../scripts). Three roles are adapted for a deploy toolchain and none is
invented: **auth** is the pack's actual trust boundary (secrets never reach `dist/`, the
config is schema-validated, the headers are strict and the deploy credential is OIDC,
never a long-lived token); **outbox** is the asynchronous delivery path (the atomic
versioned release with instant rollback, retaining old assets to survive version skew);
and **database-dataflow** is the deploy artifact dataflow (there is no client-side
database). The adaptations are stated in each diagram's legend cards.

Authored with Archify, sibling set of the facta Beautiful series.
