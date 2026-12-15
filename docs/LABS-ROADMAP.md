# Science + Labs roadmap: standing on its own feet (2026-12-15)

Where Labs-in-Science stands vs peers, what is missing for Science to be a
complete autonomous-research product on its own, and the build order.

## Peer comparison (verified against primary sources, 2026-12-15)

| Peer | Core loop | Strengths we lack | Science/Labs counter-strength |
|---|---|---|---|
| Sakana AI Scientist v1/v2 (+ Agentic Scientist) | ideation → literature search → experiment code → run → analysis → manuscript + simulated review; v2 adds agentic tree search; one v2 manuscript passed peer review (avg 6.33 at an ICLR workshop) | idea generation, experiment codegen breadth, paper writing, simulated peer review | sealed evaluators + conformance that *fail* bad programs by construction; signed envelopes verifiable offline; no trust in the runner's report |
| Deep-research agents (OpenAI Deep Research, GPT-Researcher, Tongyi DeepResearch) | question decomposition → iterative web search → synthesis report with citations | web-scale iterative search, source archiving, report UX | whole-corpus single-request reading (no retrieval loss) + deterministic quote verifier — citations are *checked*, not just formatted |
| Autonomous labs (Coscientist, A-Lab, Matter Lab Atlas, Exsilico) | plan → physical instruments → measure → learn | physical execution, real instrument drivers | simulation-only by design today; PyLabRobot adapter pattern adopted, Wei pilot path documented |
| Experiment tracking (W&B, MLflow) | log runs/metrics/artifacts, dashboards | hosted UI, broad integrations | hash-chained signed envelope + offline verification; receipts carry trust levels, not just metrics |
| Benchmarks (METR RE-Bench/PaperBench) | hard research tasks with scoring | public task suite presence | conformance-first harness (baseline must pass, broken must fail) already in core |

## What Science already has (the base it stands on)

Sealed evaluators with pinned hashes, conformance (baseline passes / broken
fails), hash-chained run envelopes, Ed25519/HMAC receipts with explicit
trust levels, evidence packs, budget-capped agent loop, Docker sandbox
option, CLI + pip distribution. Labs adds: JobSpec contracts, placement
policy, local/cloud/opencode providers (cloud fail-closed), parallel
scheduler, experiment lifecycle, molecule/synthetic pipelines, whole-corpus
evidence synthesis with citation verification, live transport proven
(1,521,736 tokens, $0).

## Missing to stand alone — ranked

1. **Deep-research toolkit** (the biggest gap vs Sakana/deep-research peers):
   iterative decompose → search → read → synthesize loop. Assets to build on:
   Context Desk corpus fetch (Europe PMC), citation verifier as the gate,
   evidence-pack output. Missing: web/arXiv/PubMed search connectors behind
   the provider contract, source archiving with hashes, multi-round
   synthesis that cites archived sources. *Without this, Science verifies
   runs but does not yet discover knowledge.*
2. **Hypothesis queue from evidence gaps**: Context Desk already emits gaps
   + clinician questions; turn them into ranked, novelty-checked hypothesis
   records (Science `problems.py` substrate) — Sakana-lite ideation with
   verification instead of pure generation.
3. **Task packs in Science's own idiom**: a `medical-evidence` example task
   (task.md + sealed evaluate.py scoring evidence maps against planted
   conflicts + broken control). Makes Labs demoable via `conformance` and
   gives the benchmark a public denominator.
4. **Report writer**: evidence pack → structured report (the DEMO.md pattern
   automated); LaTeX/manuscript generation only after 1–3 are solid.
5. **Real cloud dispatch**: RunPod/Daytona transports with keys (today
   fail-closed by design), GPU job shapes, cost receipts via metering.
6. **Receipt unification**: PEM/scheme receipts (core) vs raw+binding
   receipts (labs) — one format, or a documented bridge (see LABS.md).
7. **Public benchmark presence**: publish harness numbers on shared tasks
   (own M-suite + a PaperBench-style subset) with the rerunnable harness.

## Build order (each step eval-gated)

1. `examples/medical-evidence` task pack + conformance green (proves the
   Labs pipeline inside Science's idiom; broken control must fail).
2. Deep-research loop v1: connectors (Europe PMC web + arXiv) → archive →
   Context Desk synthesis → verifier → evidence pack. Eval: planted-conflict
   recall + citation validity on a frozen query set.
3. Hypothesis queue from gaps (records + novelty check vs corpus).
4. Receipt unification bridge (verify both formats in one CLI).
5. Report writer (evidence pack → cited report) with verifier gate.
6. Cloud dispatch spike with keys (owner-gated), cost-receipt metering.

## Peer note: Exsilico (verified 2026-12-15, exsilico.ai + Founders Inc.)

SF-based (Founders Inc.) autonomous materials lab by John Dagdelen
(Berkeley Lab/Persson group, Google Brain visiting researcher; materials
ML + literature mining) and Hugo Hernandez (world-model game engine).
Public claims: robot-operated solid-state powder synthesis (Make),
automated analysis feeding models (Measure), propose->make->measure->
decide loop with frontier LMs + literature + lab data; target 10x faster
campaigns at 1/5 cost; batteries/semiconductors/electronics markets.
Adoptable patterns for Labs: campaign controller with hash-chained steps
(`labs/campaign.py`, built clean-room), measurement ingestion as a
first-class record, literature-mining as deep-research input. Physical
execution itself remains gated (instruments/partners), consistent with
the simulation-first stance.

## Peer note: PopVax "A vaccine for Yash" (verified 2026-12-15)

PopVax's Hyderabad RNA Foundry developed a personalized mRNA cancer
vaccine for one named patient (Yashdeep Bindal, stage IV pancreatic
cancer) **in the open**: tumour/normal sequencing data and versioned
vaccine designs published (`popvax/yash`, created 2026-11-11, pushed
2026-12-14), community audits/PRs incorporated into successive designs,
contributions closed Dec 2026 as it moves to manufacturing. No licence
reported on the repo. Adoptable patterns for Science: versioned public
design iterations with review-incorporation record, sealed data
provenance (hashes + collection metadata), and "open reference for
verification" as the stated purpose — the same posture as receipts +
conformance here, applied to wet-lab-adjacent personalized medicine.
Not adoptable directly: patient-data publication (consent-specific,
single-patient ethics), any clinical claim.

## Simulation path (MuJoCo)

`examples/lab-simulation` is the no-install deterministic 2D pipette sim
(sealed evaluator, conformance-gated). The MuJoCo upgrade path — MJCF
workcell twin scored inside the sealed evaluator — is specified in
`skills/mujoco/SKILL.md` (install/verify steps, no repo installs).

## Non-goals until the above land

No physical wet-lab execution, no clinical claims, no autonomous paper
submission. Science's edge is verifiability; every expansion must keep
"verify before claiming" as the exit criterion.
