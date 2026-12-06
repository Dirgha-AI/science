# Rebase report — standalone vs M42 integrated tree (6 Dec 2026)

Method: hash-compare of `dirgha_science/`, `tests/`, `examples/`, `tools/`,
`docs/` between this repo (HEAD 76fadcc) and
`mlai/dirgha-M42-final-integration-merge` (163cfcf)
`packages/science-kit/` extracted via `git archive`.

Result:
- dirgha_science: 13 files, 0 differing
- tests: 7 files, 0 differing
- examples: 25 files, 0 differing
- tools: 11 files, 0 differing
- docs: standalone-only (deliberate, business layer not in monorepo):
  ACTION-PLAN.md, ENTERPRISE.md, INVESTOR-STORY.md, MLAI-OPENCODE.md,
  PILOT-SOW.md, PITCH-DECK.md, PRICING.md, TODAY-ROADMAP.md

Verdict: code converged — no copy needed. Standalone repo is the dev
mirror + business-docs home; monorepo `packages/science-kit` is canonical
for shipped Dirgha. Divergence policy going forward: code changes land
in standalone first, sync to monorepo via factory M-lane (as M32 did);
business docs stay standalone-only.
