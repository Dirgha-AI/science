# Master plan of action (2026-12-15)

One plan across the three repos. Principle: **Science records and verifies;
Labs executes under policy; Sancho is the clinical product surface.** ML
backends (MONAI, PyRadiomics, lifelines, nnU-Net) live in Science/Labs
Python — never bundled into Sancho's slim TS bundle. Sancho *consumes*
capabilities over contracts; it does not contain them.

## Does Sancho come with all of these? No.

Verified 2026-12-15 against `Dirgha-AI/sancho` (sancho-final): voice intake,
clinician approval, FHIR checks, receipt-key tooling. No MONAI/nnU-Net,
no radiomics, no survival analysis, no deep-research loop. Those belong to
the Science/Labs execution layer; Sancho integrates via JobSpec/receipt/
evidence-pack contracts (T12 slice pattern), keeping its bundle lean.

## Phase 0 — Submit (owner, by Wed 16 Dec 13:29 IST)

| # | Action | Owner | Gate |
|---|---|---|---|
| 0.1 | X post with repo link + demo (draft in owner's private pack) | owner | post live, unedited after |
| 0.2 | Entry form (fields measured, 498/500 chars) | owner | confirmation received |
| 0.3 | Installs unfreeze decision (disk-GREEN audit exists) | owner | invariant lifted in AGENTS.md |

Repo is already public and updated: `Dirgha-AI/science` master
(Labs packaged, medical-evidence task pack conformance 1.0/0.0, 431 tests).

## Phase 1 — Science stands alone (agent-led)

| # | Work | Gate (eval) |
|---|---|---|
| 1.1 | Deep-research toolkit v1: search connectors (Europe PMC exists; + arXiv/web) → hash-archived sources → decomposition loop → Context Desk synthesis → citation verifier gate → evidence pack | planted-conflict recall + M1/M2 on frozen query set |
| 1.2 | Hypothesis queue from evidence gaps (problems.py substrate; novelty check vs corpus) | records validate; verifier-clean |
| 1.3 | Receipt unification bridge (core PEM/schemes ↔ labs raw+binding) | cross-verify both formats in one CLI test |
| 1.4 | Report writer: evidence pack → cited structured report | verifier-clean output on fixture |

## Phase 2 — Medical backends (owner approves installs)

| # | Work | Gate |
|---|---|---|
| 2.1 | `medical` extra: PyRadiomics (BSD-3) + lifelines (MIT) adapters behind existing skill interfaces | parity spot-checks vs lite implementations on synthetic fixtures |
| 2.2 | MONAI/nnU-Net (Apache-2.0) imaging task pack `examples/medical-imaging` with sealed evaluator | conformance: baseline passes, broken fails |
| 2.3 | Read-only input mounts in local provider (input-hash invariance test) | tamper test fails closed |

## Phase 3 — Sancho integration (product)

| # | Work | Gate |
|---|---|---|
| 3.1 | Sancho live research brief: replace REPLAY synthetic brief with Labs evidence pipeline call (JobSpec via API, receipt verified in TS) | e2e: PCOS-grade brief in Sancho UI, receipt verifies in browser/CLI |
| 3.2 | FHIR validation in CI (pinned validator, `check-fhir`) | validator green on bundle fixtures |
| 3.3 | Console live wiring (adapter done; data source = real JobResults) | E1-E5 screenshot checks on live data |

## Phase 4 — Scale (owner-gated keys)

Cloud dispatch (RunPod/Daytona transports with credentials + cost
receipts), GPU job shapes, multi-provider fan-out with per-provider caps,
public benchmark presence (own M-suite harness numbers, dated).

## Standing rules (all phases)

Fail-closed policy; eval-gated done; measured numbers with artifact paths;
permissive licences only in-tree (copyleft = external process at most);
no clinical claims — simulation/fictional data until a real pilot protocol
with ethics approval exists.
