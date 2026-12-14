---
paths:
  - "skills/**"
  - "lints/**"
  - "scripts/**"
  - "tests/**"
  - "examples/**"
  - "*.md"
---

# Playbooks for `beautiful-devops-frontend` - load on demand

Before editing a skill, a policy rule, a test or a doc, read the playbook
that governs it. Do not `@`-import a playbook: this rule is the routing
entry and the always-on instruction set stays inside the harness budget.

- `PLAYBOOK_DEVOPS_FRONTEND.md` - the frontend deployment contract this repo
  implements (build once, immutable hashed assets, atomic releases, strict
  CSP at the edge, previews, health gates, rollback).
- `PLAYBOOK_MASTER.md` - the master index, precedence and cross-playbook
  invariants (`§3` is the constitution).
- `PLAYBOOK_DEVOPS_INFRA.md` - the platform and infrastructure contract the
  frontend deploy sits on (build once, sign, promote, progressive delivery,
  evidence).
- `PLAYBOOK_FRONTEND.md` - the shared frontend contract (the application
  the deploy ships).
- `PLAYBOOK_SECURITY.md` - the shared security contract (headers, CSP,
  supply chain).
- `PLAYBOOK_TESTS.md` - the shared test contract.
- `PLAYBOOK_URLS.md` - the shared contract.
- `PLAYBOOK_AUDIT.md` - the shared contract.
- `PLAYBOOK_CLAUDE_CODE.md` - the kit contract.

The copies under `playbooks/` are byte-identical to the playbook repo's
files. They are read-only here: a playbook change lands in the playbook
repo first, and the copy is replaced, never patched.

If a rule here contradicts a playbook, the playbook is the contract: change
it in the playbook repo, then re-copy it.

## Cross-repo relationship (1:n)

The playbook set is one contract with twenty-one implementations. The **1** is
[`ai-coding-playbook`](https://github.com/Facta-Dev/ai-coding-playbook); the
**n** are the Beautiful repositories - beautiful-android, beautiful-cli,
beautiful-cli-rust, beautiful-desktop-gpui, beautiful-devops,
beautiful-devops-cli, beautiful-devops-extension, beautiful-devops-frontend,
beautiful-devops-mobile, beautiful-electron, beautiful-extension,
beautiful-go, beautiful-ios, beautiful-j2ee, beautiful-mcp, beautiful-nodejs,
beautiful-python, beautiful-qt, beautiful-react, beautiful-react-native and
beautiful-rust - each under
`github.com/Facta-Dev/<name>`. This repository is one of the n and implements
[`PLAYBOOK_DEVOPS_FRONTEND.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_FRONTEND.md).

- **n -> 1**: this repo implements the contract; it never redefines it. The
  master, the frontend deployment playbook and the shared contracts are the
  source of truth. A divergence is a bug in this repo, not a new rule.
- **1 -> n**: a contract change in the playbook requires an impact check in
  this repo and in the other implementations before release.
- A gap found here is reported upstream as an issue or a patch; it is not
  patched silently in this repo.

The normative rule and the registry are in
[`PLAYBOOK_MASTER_PART3.md` §12](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_MASTER_PART3.md).
