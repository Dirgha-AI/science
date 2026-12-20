# Parity plan: Science as the unifying repo (2026-12-15)

Goal state: **100% parity** with every capability uncovered during the
Mira/Sakana/deep-research/Labs study, implemented clean-room inside
`dirgha_science` (Apache-2.0) or adopted from licence-verified permissive
alternatives. Copyleft sources stay external-process only. A capability
counts as parity only when its gate (test/eval/artifact) is green.

## Parity matrix

| # | Capability (source uncovered) | Science today | Build item | Gate |
|---|---|---|---|---|
| 1 | Sealed evaluators + conformance (Science core) | HAVE | — | circpack + medical-evidence conformance green |
| 2 | Hash-chained run envelope + signed receipts, trust levels (Science core) | HAVE | — | `verify` offline passes; tamper fails |
| 3 | Budget-capped agent loop (Science core `loop.py`) | HAVE | — | loop tests green |
| 4 | Evidence packs / VeriQ schema (Science core) | HAVE | — | pack validators green |
| 5 | Interop import/export (Sakana v3, Robin, Metriq) | HAVE (`interop.py`) | keep forwarding-compatible | interop tests green |
| 6 | Problems registry (Science core) | HAVE (`problems.py`) | feed from hypothesis queue (item 14) | registry roundtrip |
| 7 | Agent loop with tools/subagents/memory (uncovered) | DONE-lite (toolregistry + loop budget_check wiring, sealed history) | subagents via tree-search | unknown-tool rejected; every call recorded |
| 8 | Model/provider routing (uncovered) | PARTIAL (labs route table + policy.decide) | cost/quality-aware routing in scheduler (policy gate stays authoritative) | routing tests; placement never violated |
| 9 | Skill registry + plugins (uncovered) | HAVE lite (`labs/skills.py`) | plugin discovery from entry points; skill versioning | registry tests + plugin load test |
| 10 | Workspace read/write separation (uncovered) | DONE-lite (readonly input hashing in local provider; mutation flagged in JobResult) | true mounts when container provider lands | tamper test fails closed (test_readonly_inputs) |
| 11 | Token/cost accounting (uncovered) | DONE-lite (labs/usage.py normalizes API/OpenCode/repairOf shapes; budget helper) | wire into loop budgets | budget tests (test_usage 70 cases) |
| 12 | Whole-corpus evidence synthesis (Labs) | HAVE (contextdesk in labs, live-proven 1,521,736 tok) | move prompt-build into deep-research loop (item 15) | M1/M2 measured on frozen queries |
| 13 | Citation verifier keep/correct/drop (Labs) | HAVE | reuse as deep-research gate | verifier tests + live-run report |
| 14 | Hypothesis/idea generation (Sakana) | MISSING | hypothesis queue from evidence gaps; novelty check vs corpus; records into problems registry | queue roundtrip; novelty filter eval |
| 15 | Deep research loop (deep-research peers) | DONE v1 (EuropePMC+arXiv connectors live-verified; loop verifier-gated) | web connector + frozen-query recall | live smoke + fake-loop tests green |
| 16 | Experiment codegen + execution (Sakana) | PARTIAL (sealed evaluators run programs; labs jobs run tools) | sandboxed codegen proposals executed via JobSpec (local provider), scored by sealed evaluator | generated program conformance: baseline generated task passes, broken fails |
| 17 | Tree-search over experiments (Sakana v2) | DONE v1 (budget-capped best-first, kill+resume no rescore) | DAG scheduling | resume test green |
| 18 | Manuscript/report writing (Sakana) | MISSING | evidence pack → cited report writer (verifier-gated); LaTeX export later | report passes citation audit |
| 19 | Simulated peer review (Sakana) | MISSING | reviewer role: second-model critique of report/evidence, findings as records (never self-approved) | reviewer cannot approve own upstream (test) |
| 20 | Medical imaging DL (uncovered skill) | PARTIAL (imaging task pack conformance 1.0/0.0; MONAI adapter pending install) | MONAI adapter | imaging conformance green |
| 21 | Segmentation baseline (alt) | MISSING | nnU-Net (Apache-2.0) as alternate imaging backend behind same interface | same task, backend swap test |
| 22 | Radiomics (full) | DONE-adapter (lazy PyRadiomics backend, fail-closed absent) | install-gated parity check | absent/fake-present tests green |
| 23 | Survival: Cox/AFT (full) | DONE-adapter (lazy lifelines incl CoxPH; fake parity <1e-9) | install-gated live parity | absent/fake-present tests green |
| 24 | Molecule pipeline (Labs) | PARTIAL (fake backend; RDKit absent) | RDKit backend (BSD-3) when installed; docking/MD external jobs later | ranking determinism tests (exist) + RDKit smoke |
| 25 | Synthetic clinical data (Labs) | HAVE (deterministic, validated) | wire into task packs as fixture generator | determinism hash stable (exists) |
| 26 | FHIR export + validation | DONE (validator green live: HL7 7.0.10 + ndhm.in#6.5.0, 0 errors 3 warnings) | CI: `.github/workflows/fhir-validate.yml` on master (push/PR/dispatch; run 49542588739 green 2026-12-15) | validator green in CI run 49542588739 |
| 27 | Cloud/GPU dispatch (Labs T06) | PARTIAL (fail-closed adapters) | real transports with credentials + cost receipts (owner keys) | one paid-smoke receipt (owner-gated spend) |
| 28 | Desktop/console UI (uncovered inspector) | PARTIAL (labs console skeleton E1-E5) | live wiring to JobResult/receipts; halt + approval flows | screenshot checks E1-E5 on live data |
| 29 | Receipt unification (core vs labs) | DONE (canonical `dirgha.receipt/v1` schema + one verifier in `receipts.py`; trust store with `key_id` + revocation; ingest profile rejects HMAC-only/chain-only and embedded-key trust; `receipt_bridge.verify_any` delegates) | legacy writers stay compatible | frozen vectors + replay/forgery/wrong-key/revocation tests (`test_receipts_trust.py`, `test_receipt_bridge.py`) |
| 30 | Public benchmarks (research-replication task format) | DONE-offline (pinned replication corpus + task adapter + one-command harness; no external dataset copy) | expand corpus later; live judge runs stay opt-in | byte-identical clean-clone report; 0 false-clean; blocked/not_run counted; no comparative claim |
| 31 | Chat channels / account OAuth (uncovered) | REJECTED (out of scope) | — | stays rejected; revisit only with product need |
| 32 | Physical campaign loop: propose-make-measure-learn (Exsilico pattern) | DONE-lite offline (labs/campaign.py hash-chained loop, fake instrument tests) | instrument adapters (PyLabRobot pattern) when hardware/partner exists | offline campaign test green; physical gated |

## Phases (each ends eval-gated; no phase claims the next)

**P0 — Foundations hardening: DONE 2026-12-15** (read-only inputs #10, tool registry #7,
usage #11, receipt bridge #29; suite 639 passed). Loop wiring of the registry remains.

**P1 — Knowledge discovery:** deep-research loop (#15), hypothesis queue
(#14), report writer (#18), reviewer role (#19). Gate: planted-conflict
recall + citation validity on frozen queries; reviewer-independence test.

**P2 — Experiment breadth:** codegen+tree search (#16, #17), medical
backends (#20–#23) behind `medical` extra, RDKit backend (#24).
Gate: medical-imaging + medical-evidence conformance; parity spot-checks.

**P3 — Product surfaces:** FHIR validator in CI (#26), console live wiring
(#28), cloud dispatch (#27, key-gated), public benchmarks (#30).
Gate: validator green; E1–E5 on live data; dated benchmark table.

## Parity definition

100% = rows 1–30 green (31 stays rejected by decision). A row is green only
with its gate artifact committed. Progress is reported as
`parity: N/30` with the matrix above as the single source — no capability
is claimed from documentation alone.
