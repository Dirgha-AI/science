# Changelog

All notable changes to Dirgha Science are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/); versions follow
[Semantic Versioning](https://semver.org/) (pre-1.0: minor additions are features).

## [Unreleased]

### Changed
- **Original Science banner restored.** `docs/assets/dirgha-science-banner-v2.png` and the README alt text return to the pre-27-December versions; the version reconciliation to `0.2.0.dev0` and the release-channel note from #29 are kept.

### Added

- **Typed robotics experiment DAG runner (SANC-491).** `dirgha_science/robotics.py` adds the `dirgha.robotics_dag/v1` schema (fixed seeds, suite, LeRobot Parquet/JSONL dataset, policy checkpoint, safety envelope, promotion thresholds, typed stages with acyclic `needs` edges) and `dirgha-science robotics run|verify`. The runner hashes the dataset tree and canonical episode content (LeRobot v3 Parquet via `pyarrow`, or JSONL; a missing `pyarrow` is `parquet_backend_missing`, never a silent skip), recomputes every episode's rolling SHA-256 over `float32le(state || action)`, checks recorded actions and per-episode torque/contact metrics against the envelope, computes success rate and worst-episode grasp quality, and writes a hash-chained `dirgha.robotics_dag_result/v1`. Policy promotion is deterministic: `promote` only when every upstream stage passed and `policy_sha256` matches; otherwise `block` with sorted named reasons (`trace_mismatch`, `safety_violations_exceeded`, `success_rate_below_threshold`, `grasp_quality_below_threshold`, `policy_sha256_mismatch`). `verify` recomputes the event chain and `result_sha256` offline. Smoke-tested against the 37-episode/1,722-frame LeRobot v3 `dex-arm-01-sim` dataset. `tests/test_robotics_dag.py` covers DAG validation, JSONL/Parquet hashing, one-byte mutation detection, replay mismatch, safety and grasp blocking, policy-hash blocking, tamper detection and CLI exit codes. Docs: `docs/ROBOTICS.md`.

- **Tamper corpus for run records** (`benchmarks/tamper-corpus/`): 92 cases
  with known tampering and an expected verdict in `cases.json`, covering
  modified outputs (edited score, event type, budget), deleted / reordered /
  appended / truncated / duplicated / invalid events, swapped manifests and
  receipts, replayed receipts, missing signatures, wrong and revoked keys,
  modified / swapped / deleted / truncated / reordered evidence, path
  traversal, evaluator-seal tampering, canonical and legacy receipt dialects,
  and CLI exit codes. `run_corpus.py` builds clean HMAC and Ed25519 runs, derives
  each tampered copy, runs the offline verifier and records `results.json` /
  `results.md` deterministically (no timestamps or absolute paths). Recorded
  result: **92/92 matched**. `tests/test_tamper_corpus.py` runs the corpus in CI
  and checks the committed results are current.

- **Ed25519 signing in the CLI.** `dirgha-science keygen` writes an Ed25519
  keypair (PEM, private key mode 0600, refuses to overwrite without `--force`);
  `run`, `inverse` and `import-robin` accept `--ed25519-key-file` and sign the
  receipt with scheme `ed25519-v1`; `verify --pub-key-file` / `--trust-store`
  already resolved the public key. Passing both `--key-file` and
  `--ed25519-key-file` is refused with exit 2. New receipts carry
  `signature_scope: "receipt-v2"` and sign the canonical receipt body (all
  fields except the signature), so editing `issued_at` or `task_id` now fails
  verification; legacy receipts without the marker keep verifying over
  `head_hash`. `verify_run` also cross-checks `receipt.task_id` against the
  manifest. A receipt missing its `signature` key is now classified as core and
  reported as `malformed_core_receipt` instead of `unknown_format`.

- **Evaluator re-hash check from the run record.** `RunEnvelope` copies the
  sealed evaluator to `sealed/evaluate.py` and pins it in the manifest
  (`sealed_evaluator`); `verify_run` re-hashes it against `evaluator_sha256`
  automatically and fails closed when it is modified or missing. `verify
  --task-dir` still re-hashes the live `task.md`, `evaluate.py` and canonical
  `spec.json`. Legacy runs without an embedded evaluator keep reporting
  `seal: unchecked` without `--task-dir`.

- **SLURM backend with `sacct` accounting in the run envelope.** The scheduler
  protocol (`providers.Provider`: one `name`, one `run(spec) -> JobResult`) now
  has a cluster backend, `dirgha_science/labs/providers_slurm.py`, registered
  as `slurm` and placed as self-hosted infrastructure (a cluster the operator
  controls, alongside `self-hosted-k8s`, so every registered data class is
  allowed; routing prices it as unknown cost, never free). `SlurmProvider`
  submits with `sbatch --parsable --wrap`, then polls
  `sacct --noheader --parsable2 --format=JobID,State,Elapsed,AllocCPUS,AllocGRES,MaxRSS,ExitCode`
  until the job reaches a terminal state, and reports what the cluster charged
  instead of estimating it: elapsed seconds, allocated CPUs, allocated GPUs
  (parsed from `AllocGRES`, including `gpu:a100:2` and MIG-style GRES) and max
  RSS go into `JobResult.usage`; `record_accounting` writes the full row (job
  id, state, exit code, signal, elapsed, CPUs, GPUs, RSS) into a run envelope
  as a `cluster_accounting` event, so the numbers a cluster charged verify
  offline with the rest of the chain. Refusals are named, never silent:
  `sbatch_not_found`, `sacct_not_found` (both resolved before anything is
  queued), `sbatch_failed`, `job_id_missing`, `sacct_failed`,
  `sacct_missing_row`, `sacct_unparsable`, `unknown_job_state`,
  `job_never_started` and `slurm_timeout`. `tests/labs/test_slurm_backend.py`
  fakes the sbatch/sacct boundary with canned `--parsable2` output and a fake
  clock: the parsers, the poll loop, every refusal path, a batch through
  `run_batch`, and a tamper check that a rewritten accounting event breaks the
  chain. No job was submitted to a real cluster by this change.

- **A differentiable forward model and a gradient-based inverse problem, recorded
  as a run.** `dirgha_science/inverse.py` is a scalar reverse-mode autodiff
  (`Var`, `backward`, `exp`/`log`/`sin`/`cos`/`tanh`) with the forward model
  `y(t) = sum_k a_k exp(-t / tau_k)` and mean-squared-error loss, so
  `dL/dtheta` is exact rather than finite-differenced. Decay constants are
  parameterised as `tau_k = exp(phi_k)`, so positivity is structural and the
  optimiser (Adam by default, plain gradient descent on request) searches an
  unconstrained vector. `fit` stops when `max|dL/dz| <= gtol` or when the
  iteration cap is spent, and reports the engine's convergence block
  (`converged`, `criterion`, `iterations`, `residual`) rather than a private one
  — an unconverged fit is refused with `unconverged-sweep`, like any other
  sweep. The new `dirgha-science inverse <task_dir>` verb reads `inverse.json`,
  fits the model, pins the loss trace as `evidence/loss_trace.json`, scores the
  recovered parameters with the task's sealed evaluator, and writes the same
  envelope: `inverse_problem`, `model_fit`, `sealed_evaluation` (with the fit's
  convergence block) or `evaluator_refused`, and a signed receipt. New
  `tests/test_inverse.py` and `tests/fixtures/inverse/` recover a known
  two-term truth (`a = [2.0, 0.8]`, `tau = [1.2, 6.0]`) to under 1% from a
  displaced initial guess, check the autodiff against finite differences, and
  refuse a starved fit with `unconverged-sweep`.

- **`compare(run_ids, metric)`: a bootstrap interval and a signed comparison
  record** (`dirgha_science/compare.py`, record schema
  `dirgha.comparison/v1`). The registry stores runs; nothing compared them, so
  "A is better than B" could only be asserted by putting two numbers side by
  side. `compare` reads each run's *recorded* metric out of its own verified
  envelope and returns `delta = mean(candidate) - mean(baseline)` with a
  bootstrap interval, its level (default 0.95), resample count (10,000) and
  seed (0) stated in the result. Observation units are the values a run
  records for the metric — a per-observation vector (per item, seed or fold),
  or one value per run when an arm holds several replicate runs
  (`{"baseline": [...], "candidate": [...]}`); a single scalar per arm is a
  point estimate and is refused with `insufficient-samples` rather than
  reported as a zero-width interval. The interval is a **studentized**
  bootstrap (bootstrap-t) by default because the plain percentile interval
  covers the truth about 90-94% of the time at twelve to forty observations
  against a nominal 95%; `method="percentile"` is available and the method is
  recorded either way. Coverage of the default method on 100 simulated draws
  of a known 0.10 difference is asserted in `tests/test_compare.py`.
  Comparisons **refuse** rather than compare unverified numbers: a run that is
  missing (`run-missing`), not an envelope (`run-not-a-run`), tampered
  (`receipt-unverified`), unsigned (`receipt-unsigned`), without that metric
  (`metric-missing`, `metric-not-numeric`), flagged `converged: false`
  (`unconverged-sweep`, matching `convergence.py`: a refusal is not a low
  score), or too small to resample (`insufficient-samples`) stops the whole
  comparison. The record is signed with the existing Ed25519 writer in
  `labs/receipts.py` — no second signing format — binding the run ids, each
  run's `manifest_sha256` / receipt digests, the metric, seed, resamples,
  level and the values, so a later auditor can re-derive the interval;
  `verify_comparison` does that re-derivation and catches an interval edited
  after signing even when the key is trusted.

- **`draft` from a verified evidence map, cited sentence by sentence**
  (`labs/contextdesk/draft.py`, `contextdesk draft`). Verification proves each
  evidence item resolves to a verbatim corpus span; it says nothing about the
  prose, so a draft could look cited and not be. `draft_from_evidence_map()`
  refuses a map whose verify report did not pass, whose item has no verdict, or
  whose item the verifier dropped - so a map edited *after* verification fails
  even with a green report - and then emits one section per explanation, its
  claims as bullets, and the cross-document conflicts, with every claim sentence
  carrying an `[evidence_id]` marker that resolves in that map. `audit_draft()`
  and `validate_draft()` read any draft back, including one a model wrote, and
  reject an uncited sentence or a citation that does not resolve, naming the
  reason and the offending span. Gaps and `model_synthesis_claims` are claim
  sentences with nothing to cite, so they are recorded in the draft census with
  the reason rather than drafted. Quoted spans are kept whole when splitting
  sentences, so a full stop inside a verbatim quote cannot manufacture an
  uncited fragment. New `tests/labs/test_draft.py`.

- **PySCF, OpenMM and Materials Project adapters behind `CloudLab`.** Three
  engines now reach a run or a campaign through the existing seam
  (`name` + `submit(experiment) -> CloudRun`) instead of a code path per
  provider: `labs/pyscf_backend.py` (SCF/MP2/CCSD energies in Hartree),
  `labs/openmm_backend.py` (potential energy after minimisation and optional
  integration, on the deterministic `Reference` platform), and
  `labs/materials_project.py` (energy above hull by `material_id` or
  `formula`). Each imports its library lazily, raises `BackendUnavailable`
  with a named reason when it is absent, and never substitutes a number: an
  unconverged SCF, a missing document and an untabulated hull energy each come
  back as `status="failed"` with a `reason`. The Materials Project adapter is
  key-gated and refuses with `missing_credentials: MP_API_KEY ...` before any
  query, so an unset key is a stated refusal rather than an empty result.
  Wrong input is a `ValueError` naming the field *before* any library check, so
  the refusal paths are testable with no heavy dependency installed: the tests
  fake each library at the import boundary and never touch the network,
  meaning the real PySCF, OpenMM and hosted-query paths were not executed in
  CI. New extras `md` (openmm) and `materials` (mp-api), and
  `tests/labs/test_pyscf_backend.py`, `test_openmm_backend.py`,
  `test_materials_project.py`.

- **Referee mode: the strongest falsification attempt per claim (SCI-08).**
  Nothing in the pipeline asked what evidence stands against a claim; the
  citation contract, the convergence block and retraction awareness only make
  the supporting record honest. `labs/referee.py` now refutes every
  `explanations` entry of an evidence map and records one of four outcomes, with
  the attempt and the `evidence_id`s it cites: `falsified` (cited records
  contradict the claim and none support it), `weakened` (supporting and
  contradicting records, or a documented `cross_document_conflicts` entry on the
  claim's subject), `survived` (a grounded attempt found no contradicting
  record -- survival relative to these records, never "verified"), and
  `untestable` (the map holds no record that could bear on the claim, or every
  attached record is `unclear`; recorded as an absence, not filled in). An
  attempt with no citation is refused (`UncitedAttemptError`), as is one citing
  an evidence id the map does not hold (`UnresolvableCitationError`); an
  `attacker` (a model, in production) may sharpen the attempt but the outcome is
  derived from the map's own recorded stances. `dirgha-science research` writes
  a `referee` block into `run.json` with one verdict per claim, a count per
  outcome and the vocabulary that defines each, and the evidence-slice run
  signs the same block into its receipt. Schema:
  `dirgha_science/schema/referee.schema.json`. Tests:
  `tests/labs/test_referee.py`.

- **arXiv bundle with hashed figures and cited run ids** (`dirgha_science/bundle.py`,
  `dirgha-science bundle build|verify`, `docs/ARXIV-BUNDLE.md`). A finished run
  can now leave as a submission directory that carries its evidence: the
  manuscript source, the figures, `CITATION.cff`, a DOI-ready metadata stub in
  `arxiv-metadata.json`, and `manifest.json` (`dirgha.arxiv-bundle/v1`), which
  hashes every figure and source file (sha256, plus `body_sha256` over the
  manifest itself) and binds every cited claim to the run id behind it — with that
  run's `envelope_manifest_sha256` and `receipt_head_hash` recorded next to the
  claim, so a number in the text traces to an envelope that re-hashes offline.
  Cited means marked: a claim counts only if the manuscript marks it with
  `\claimref{id}` (defined by the generated `dirgha-claims.sty`) or `% claim: id`,
  and the builder writes `evidence.tex`, a claim → run → digest table the paper
  can `\input`. The builder refuses rather than glosses, with a named reason and
  nothing written on any of: a claim with no run id
  (`claim-without-run-id`), a figure the manuscript draws that `figures[]` never
  declares (`figure-not-in-manifest`), a declared figure missing on disk
  (`figure-missing`), a run id with no envelope (`run-not-found`), an envelope
  that does not verify (`run-unverified`), an unmarked claim
  (`claim-not-cited-in-manuscript`), a marker with no claim
  (`claim-ref-undefined`); `bundle verify` fails with `figure-hash-mismatch`,
  `source-hash-mismatch` or `manifest-hash-mismatch` when anything is edited after
  hashing, and `--runs-root` re-verifies the envelopes too. `bundle` exits 4 on a
  refusal. Unsigned (`unsigned-dev`) envelopes are named in
  `verification.runs_unsigned` rather than passed off as authenticated. New
  `tests/test_arxiv_bundle.py` (20 tests: build + verify round trip, a figure
  altered after hashing, a manifest claim digest edited, a tampered envelope, and
  each refusal path).

- **Dirgha Train (`dirgha_science/train/`, `dirgha-science train ...`).**
  Receipted fine-tuning: `init`, `audit`, `review`, `split`, `run`, `eval`,
  `export`, `card`, `receipt`, `verify` and `public-eval`. The data layer
  validates the DDM schema and charter consistency, hashes every file, enforces
  a licence manifest (a non-commercial or undeclared licence fails closed),
  scans near-duplicates (word 3-shingle Jaccard) and builds a group-disjoint
  train/holdout split with a leakage check. The review layer runs three blind
  agent reviewers (particle-1, deepseek-v4.1-flash-1214, glm-5.4), computes
  pairwise Cohen's kappa, accepts unanimous or 2-of-3 majority verdicts with
  the dissent recorded, sends 1-1-1 splits to a fourth adjudicator, records
  per-row provenance (model id, prompt hash, seed, date, verdict) and fails
  closed with `--require-reviewed`. The runner layer generates a complete
  Unsloth Kaggle kernel (notebook, training script, config, gates, dataset
  metadata, hashes baked in) and submits through the Kaggle CLI only when
  credentials exist. The eval layer scores rules, TF-IDF, zero-shot and
  adapter predictors on the holdout and hard test (macro F1, balanced
  accuracy, false-ALLOW on danger, over-refusal, per-language, ECE) and
  applies the gate. The record layer writes the model card, dataset card and
  cost ledger and signs the run with the existing Ed25519 envelope
  (`dirgha_science.envelope`), verified offline by `verify_run`. The same
  verbs are exposed as MCP tools (`train_*`) in `tools/science_mcp.py`.
  New `tests/test_train.py`.
- **Five science skills, each with an offline eval set and two harness
  contracts.** `skills/literature-triage`, `skills/dataset-curation`,
  `skills/repro-package`, `skills/referee-response` and
  `skills/figure-integrity` teach the loop this engine records: triage a
  source set through the retraction-aware `research` verb and keep every
  exclusion with its reason, establish a dataset's licence, hashes and split
  disjointness, assemble a run into a package whose members are pinned by
  digest and whose trust level is verified, answer a referee point by point
  from the evidence map, and check a figure's numbers against the record it
  cites. Each ships `skills/<name>/eval/{cases.json,check.py}` — 28 cases in
  total, run offline by `tools/skill_evals.py` (no network, no model call;
  the retraction and bibliography-identity steps call
  `dirgha_science.labs` directly so engine drift fails the eval).
  `tools/skill_harness.py` validates every skill against the Dirgha agent
  runtime's loader contract (`Dirgha-AI/dirgha`
  `app_server/_upstream/core/skills/catalog.py` at `31da0ee`: `SKILL.md`
  ≤ 64 KiB, name ≤ 64 characters lowercase-hyphenated, description ≤ 1,000
  characters) and the portable Agent Skills contract that Claude Code and
  OpenCode read (description ≤ 1,024 characters, directory named for the
  skill), and installs into `~/.claude/skills` and
  `~/.config/opencode/skills`. New `tests/test_skillpacks.py` fails the
  build if any skill loses a case or a harness contract.

- **Convergence block and an evaluator refusal for unconverged sweeps.** An
  evaluator that scores an iterative sweep may now report
  `{"score": x, "convergence": {"converged": bool, "criterion": str,
  "iterations": int, "residual": number}}` on its verdict line
  (`dirgha_science/convergence.py`, schema
  `dirgha_science/schema/convergence.schema.json`). `converged: false` is a
  refusal, not a low score: `parse_evaluator_output` drops the number,
  `EvalResult.refused` / `refusal_reason` say `unconverged-sweep` (or
  `convergence-block-invalid` for a malformed block), conformance fails a
  refused baseline with that reason, `dirgha-science run` records
  `evaluator_refused` and exits 3, and the loop records the refusal per
  attempt. The run manifest now declares `run_schema:
  dirgha.science.run/v2`; v1 envelopes (no `run_schema`, no block) verify
  unchanged. New `tests/test_convergence.py` and fixtures, including a
  deliberately unconverged baseline that must fail the gate and an unconverged
  negative control that must fail by refusal rather than by number.

- Retraction and correction awareness at citation ingest (`labs/retractions.py`).
  The citation contract proves a quote is verbatim but cannot see that the paper
  was retracted, so a run could cite a withdrawn work and pass every check.
  Connectors now carry the notices out of the payloads they already fetch --
  `is_retracted` / `is_paratext` / `type` on an OpenAlex work, `pubTypeList` and
  `commentCorrectionList` on a Europe PMC record -- as `retracted`,
  `retraction_evidence`, `paratext` and `correction` fields on `SourceRecord`.
  Ingest drops a retracted or paratext source from the corpus and names it, with
  its DOI and the exact evidence string, in `collection.excluded` of `run.json`
  (e.g. `"reason": "retracted (openalex:is_retracted=true doi=...)"`); a
  synthesizer that cites a withheld record is told `record is withheld at
  ingest: <reason>` instead of a bare "does not resolve". Corrections are
  recorded and flagged, never dropped (the archived manifest, the prompt header
  and the prompt instruction all carry the notice), because a correction amends
  a paper while a retraction withdraws its claim. A retraction stated by any
  connector survives the fan-out merge, and an unreadable flag reads as "no
  claim" so a field-shape change cannot crash an ingest. New
  `tests/labs/test_retraction_awareness.py`; `docs/DEEP-RESEARCH.md` documents
  the rule.

- Verified provider metering: `dirgha_science/metering.py` parses the
  provider's own usage block out of a response body, a JSON-lines log or an
  SSE stream (`prompt_tokens`/`completion_tokens`, Anthropic's
  `input_tokens`/`output_tokens`, the OpenCode `tokens.input`/`output`/
  `cache.read` shape, `*_details` reasoning and cached counts, the model id,
  and a provider cost field when the provider sends one), and `meter_verified`
  now means provenance only: true when the reported number came from that
  block, false with a `meter_reason` when the provider returned no usage or a
  malformed one, so "not measured" can no longer read as "measured zero".
  Worker-claim agreement moved to `claim_match`/`discrepancy_pct`;
  price-table estimates (`estimated_reading`) and no-provider runs
  (`unmetered_budget`) are labelled rather than verified. `tools/run_h2o_pack.py`
  gains `--provider-response` for a real provider body (and its stale
  `science_kit` import is fixed).
- `dirgha-science research`: the deep-research loop in
  `dirgha_science/labs/deepresearch.py` is now a CLI verb instead of a library
  only tests and two scripts called. It fans a query out to live connectors
  (`--connector europepmc|arxiv|openalex`, repeatable), dedupes hits by a
  sha256 identity (DOI when present, else lowercased title + year + first
  author) while keeping every connector that returned the work in `sources`,
  archives each source by text hash, synthesises now (`--synthesis-json`,
  `--synth-cmd`) or records `status="awaiting_synthesis"` honestly with exit
  code 2, and verifies every quote before calling the run complete (exit 0
  verified, 1 bad input, 2 awaiting synthesis, 3 unverifiable). New
  `labs/research_cli.py`, `docs/DEEP-RESEARCH.md`, and
  `tests/labs/test_research_cli.py`.
- Tamper-evident research runs: `dirgha-science research --key-file key.bin`
  writes `manifest.json` (every artifact the run wrote, pinned by sha256 and
  byte count) and signs it into `receipt.json` with the existing Ed25519 writer
  in `labs/receipts.py`, so a second machine can check that the `run.json` it
  holds is the file the run produced. `dirgha-science verify RUN --key-file
  key.bin` exits 0 on an intact run and 1 with a named reason on a changed byte
  (`sha256 mismatch: run.json hashes to …, the signed manifest pins …`), a
  rewritten manifest, the wrong key, a missing artifact or a missing receipt.
  Without a key the run is unsigned and says so: a manifest, never a receipt
  that proves nothing. New `labs/research_receipt.py` and
  `tests/labs/test_research_receipt.py`.
- `OpenAlexConnector` in `labs/connectors.py`: OpenAlex works search that
  rebuilds `abstract_inverted_index` into plain text and raises `ConnectorError`
  on a malformed index (empty, non-list positions, duplicate or missing
  positions) rather than returning a half sentence. Europe PMC and arXiv now
  fill the same `doi`/`year`/`authors` identity fields so the fan-out can merge
  one work across databases.
- `MultiConnector` in `labs/deepresearch.py`: fan one query out to several
  connectors, merge duplicates by `identity_key`, and record a failing
  connector in `errors` instead of aborting the rest.
- `labs/contextdesk/schemas.py` split into `schemas_core.py` (the
  domain-neutral citation contract plus `core_evidence_map_schema()`) and
  `schemas_clinical.py` (the dossier sections). `schemas.py` re-exports both;
  `EVIDENCE_MAP_SCHEMA` keeps its `$id` (`urn:contextdesk:evidence-map:0.1`)
  and its exact values, pinned by a canonical-JSON sha256 in
  `tests/labs/test_research_cli.py`.

- `skills/llm-training-and-inference/SKILL.md`: a skill for the vendored
  pretrain-index v0.5.0 corpus (354 technique specs, 1,450 lite-graph edges, 24 lab
  dossiers), with the read-only endpoints that answer today and the ones that return
  404/405, so an agent reads the static artifacts instead of probing for an API.

- Unified anchor proof-format registry (supersedes #8): `dirgha_science.anchor`
  now holds a single `FormatRegistry` (`ANCHOR_PROOF_FORMATS`) of registered
  proof-format handlers (each with a unique `name`, `verify(...)`, and
  `describe()`; the registry rejects duplicate names). It merges the SC7 ELN
  fixture formats (`rfc3161-fixture` / `ots-fixture`, HMAC-optional structural
  proofs) with the SC8 pluggable release providers (`ots-style-v1` /
  `transparency-log-style-v1` / `rfc3161-style-v1`) into one module instead of
  two parallel designs. Legacy helpers (`verify_anchor_proof`,
  `make_rfc3161_fixture`, `make_ots_fixture`, `make_fixture_anchor`,
  `create_anchor`, `verify_anchor`, `verify_anchor_file`) are preserved as thin
  registry wrappers so existing `eln.py` callers and tests keep passing.
- Release / external-review pack (SC8): `dirgha_science.release` builds a
  deterministic, offline-verifiable release directory — a CycloneDX-shaped
  SBOM, an offline licence scan (denied licences fail closed), an
  Ed25519-signed manifest, an optional anchor proof binding the manifest, and
  an external-reviewer checklist + evidence index. New CLI verbs `anchor`
  (`create`/`verify`), `release` (`build`/`verify`), and `truth-pass`.
- Docs truth pass: `dirgha_science.truthpass` and `tools/docs_truth_pass.py`
  flag stale version/CLI labels, blocked-status claims, and affirmative
  medical/GxP claims (negated scope statements are ignored). See
  `docs/EXTERNAL-REVIEW.md`.

- ELN/RO-Crate `.eln` interop (SC7): deterministic offline export of runs and
  evidence to an `.eln` zip with RO-Crate JSON-LD metadata and per-file
  sha256/size, local structural RO-Crate validator, fail-closed import back
  into run/evidence records with hash-chain verification, and an optional
  offline anchor hook (`rfc3161-fixture` / `ots-fixture`) with tamper/absence
  fail-closed proof verification. CLI: `export-eln`, `import-eln`,
  `validate-eln`, `verify-anchor`; docs in `docs/ELN-INTEROP.md`; tests in
  `tests/test_eln.py` with fixtures under `tests/fixtures/eln/`.
- Canonical receipt unification + trust store (SC2): `dirgha.receipt/v1` schema and one offline verifier (`dirgha_science.receipts`) covering canonical, core, Labs, and ContextDesk receipts; `dirgha_science.trust_store` with `key_id` lookup and explicit revocation; strict ingest profile (`verify_for_ingest` / `profile="ingest"`) requiring Ed25519 from an active trusted key and rejecting HMAC-only/chain-only/embedded-key receipts; `ReplayGuard` replay rejection; frozen cross-format vectors in `tests/fixtures/receipts/vectors.json`; `verify_run(..., trust_store=...)` and `dirgha-science verify --trust-store`.
- SC5 offline benchmark interop: pinned research-replication task corpus
  (`benchmarks/replication-corpus/`), deterministic adapter/scorer with
  explicit `pass`/`fail`/`blocked`/`not_run` statuses and reasons
  (`dirgha_science/benchmark.py`), and one-command offline harness
  (`tools/sc5_harness.py`) emitting deterministic dated JSON + Markdown reports
  with a false-clean assertion and blocked/not_run counts; docs in
  `docs/BENCHMARK-HARNESS.md`.
- Parity harness row 30 now executes the pinned replication corpus offline
  instead of reporting `not_run`.
- Report/notebook surface (`dirgha_science.labs.report_surface`): verifier-gated
  report builder over claims and hash-pinned artifact/receipt evidence with named
  block reasons (unresolved claims, dangling refs, hash mismatches, planted
  conflicts), deterministic escaped Markdown/HTML export, minimal nbformat-4
  notebook record round-trip, and independent reviewer approval with hash-bound
  (optionally Ed25519-signed) records; self-approval raises `SelfApprovalError`.
  See `docs/REPORT-SURFACE.md`.
- SC4 workflow/repro metadata interop: deterministic import/export adapters for
  four external workflow and experiment metadata formats, pinned git commit +
  container digest + environment fingerprint + input/output hashes, round-trip
  fixtures, named mismatch errors, optional on-disk digest re-check, and honest
  `recorded` / `re-executed` / `reproduced` labels (`reproduced` only after a
  matching re-execution record). CLI: `dirgha-science workflow
  import|export|compare|recheck`. See `docs/WORKFLOW-INTEROP.md`.
- Content-addressed artifact store (`dirgha_science.artifacts`): SHA-256 + size
  manifests with unique id/path pins, optional deduplicating CAS directory,
  fail-closed `verify_store` re-hashing on swap/truncate/duplicate/missing or
  manifest pin mismatch, deterministic RO-Crate and PROV JSON-LD exports with
  offline structural validation and stable bundle hashes, plus
  `artifacts add|verify|export|prov|verify-crate` CLI commands
  (`docs/ARTIFACTS.md`).
- Seal and evidence integrity at verify: `verify_run(..., task_dir=...)` re-hashes
  `task.md`/`evaluate.py`/canonical `spec.json` against manifest pins; new
  `evidence_attached` events record `sha256` + `bytes` and verify re-hashes
  evidence files; reports carry `seal`/`evidence` (`unchecked|verified|failed`);
  missing or mismatched files fail closed. CLI adds `verify --task-dir`.
- Clean-room medical skills replication (registry/router, radiomics-lite, Kaplan-Meier); alternatives study in `docs/ALTERNATIVES.md`.
- `dirgha_science.labs` subpackage: JobSpec contracts + placement policy,
  sandbox providers/scheduler, trust receipts, experiment lifecycle,
  molecule/synthetic pipelines, and the vendored Context Desk whole-corpus
  evidence engine (see `docs/LABS.md`). Optional `labs` extra
  (pydantic + cryptography); core remains stdlib-only.
- `examples/medical-evidence` task pack: sealed evaluator scoring cited
  evidence maps (citation validity + verbatim quote fidelity); baseline
  conformance 1.0, broken control 0.0.
- `docs/LABS-ROADMAP.md`: peer comparison (Sakana AI Scientist, deep-research
  agents, autonomous labs) and the gaps to standing alone.

### Fixed

- **Dirgha Train config loading without PyYAML.** `train/config.py` treats PyYAML as optional, but `load_config` fell back to `json.loads` on a `.yaml` file, so a hand-written `train.yaml` raised `JSONDecodeError` in environments without PyYAML (including `tests/test_train.py::TrainConfigTests::test_load_validate_hash`). When PyYAML is absent, `load_config` first tries `json.loads` (so JSON content in a `.yaml` file still loads) and then uses a built-in `parse_simple_yaml` for the `train.yaml` subset: nested block mappings and block sequences (indented deeper than the key or at the key's indent, as `yaml.safe_dump` writes them), block keys containing colons (quoted or unquoted), flow lists and maps (including quoted keys containing `:` and backslash-escaped quotes), single- and double-quoted strings, `#` comments outside quotes, JSON configs, and YAML 1.1 plain scalars (ints with `0x`/`0b`/leading-0 octal/underscores/sexagesimal, floats with `.inf`/`.nan`/underscores, booleans `true/false/yes/no/on/off`, null). Plain scalars match `yaml.safe_load` on that subset (`test_parse_simple_yaml_scalar_parity_with_pyyaml`); timestamps stay plain strings (quote dates in `train.yaml`), and anchors/aliases, explicit tags, block scalars (`|`/`>`), multi-line flow collections and merge keys are not supported. New regression tests cover the `yaml.safe_dump` round-trip, comments, flow maps and escaped quotes, JSON content in a `.yaml` file, malformed input, and the forced fallback (`config.yaml = None`); `tests/test_train.py` 30 passed with PyYAML installed and with it blocked.

- **Dirgha Train Kaggle v4 readiness.** Runtime fixes found on the Kaggle image plus the v4 data changes: the generated notebook now finds the dataset mount at `/kaggle/input/datasets/<owner>/<slug>/` (probing the flat path, the `datasets/<owner>/<slug>` and `<owner>/<slug>` paths, and any directory under `/kaggle/input` holding `train.jsonl`, `holdout.jsonl` and `hard_test.jsonl`, and printing the listing on failure), embeds `train_unsloth.py` in the notebook as base64 and writes it to `/kaggle/working/train_unsloth.py`, and runs it with `subprocess.run` so a non-zero exit fails the kernel instead of reporting COMPLETE; the Kaggle username is resolved before the notebook is generated. `SFTConfig` kwargs are built from `inspect.signature`: `max_length` vs `max_seq_length`, `warmup_ratio` vs `warmup_steps` (float ratio), unknown keys dropped and logged as `sft_kwargs_dropped`; `unsloth` is imported before `trl`. `group_disjoint_split(..., freeze_holdout_ids=...)` keeps a prior holdout fixed and fails closed when a frozen group gains rows outside the frozen set (`split.freeze_from` in `train.yaml`; `audit`, `split` and `_ensure_split` read it). The generated notebook's `evaluate_gate` now checks `over_refusal_ddm11_rate` on the holdout as well as the hard test, matching the CLI gate. Tests: `tests/test_train.py` 24 passed.

- **Dirgha Train `run --submit` on Kaggle.** Dotted run ids were not legal Kaggle slugs and a kernel could not share its dataset's slug: slugs are now sanitized with `re.sub(r"[^a-z0-9]+", "-", ...)` (`arniko-decision-1.5b` becomes `dirgha-train-arniko-decision-1-5b`), the kernel gets its own `-qlora` suffix while `dataset_sources` still points at the dataset, `kaggle datasets create` falls back to `kaggle datasets version` when the dataset already exists, and `KaggleTransport._run` decodes output as UTF-8 with replacement instead of crashing on cp1252. The CLI submit test now blocks Kaggle credentials and asserts the Kaggle CLI is never called; two regression tests cover the slugs and the dataset-version fallback.

- MCP `science_verify` now requires a configured Ed25519 trust root
  (`SCIENCE_PUBKEY_FILE` or `--pubkey`) and rejects chain-only/unsigned
  envelopes; the inspector verifies against a configured trust root instead
  of a pubkey read from inside the run directory.

## [0.1.0] — 2026-12-06

First public release, published as **Dirgha Science** (repo `Dirgha-AI/science`,
distribution `dirgha-science`, import package `dirgha_science`).

### Added

- Sealed task contracts with hash-pinned evaluators and conformance gating
  (baseline must score; broken-program negative control must fail or score worse).
- Hash-chained, signed run envelopes (`manifest.json`, `events.jsonl`,
  `receipt.json`) with fully offline verification (`verify_run` / CLI `verify`).
- Receipt signing: HMAC-SHA256 dev scheme in the CLI (key file or
  `SCIENCE_KIT_KEY` env), Ed25519 (`ed25519-v1`) in the library via the optional
  `signing` extra; trust levels (`hmac-verified` / `ed25519-verified` /
  `chain-only`) are explicit, and the CLI rejects chain-only by default.
- Evidence packs (VeriQ schema): claims must cite evidence refs, assumptions must
  name sources, limitations are required.
- CLI: `init`, `conformance`, `run`, `verify`, `pack`, `paper`,
  `import-robin`, `problems` (list/board/sign, signed-only board enforcement).
- Agent/worker loop with step and wall-clock budget caps and a signed ledger;
  deterministic reference workers and a coding-agent command worker.
- Interop: Sakana v3 task import + Metriq export, Robin output ingest into
  sealed envelopes (see `docs/INTEROP-PROOF.md` for the public proof run).
- Examples: `circpack-mini`, `circpack5`, `quantum-grover`, `quantum-pack`
  (H₂O/STO-3G evidence pack), `h2o-evidence`.
- `LICENSE` (Apache-2.0), professional README, and `AGENTS.md` agent guide.

### Fixed

- Relative task paths: `load_task`/`run_evaluator` now resolve absolute paths,
  so `conformance examples/circpack-mini` works from any cwd (previously the
  evaluator subprocess mis-resolved `evaluate.py` and exited 2).

### Notes

- Internal development builds were versioned `0.2.0.dev0`; `0.1.0` is the first
  public release number.
- The internal monorepo sync-staging copy (`integration/sync-redteam/`) is no
  longer shipped in the public tree; it remains available via git history and
  can be re-staged from `dirgha_science/` (now the canonical package name).
