# Labs in Science: primitives mapping (2026-12-15)

`dirgha_science.labs` packages the Labs execution layer into Science rather
than maintaining a parallel repo. This note maps overlapping primitives so
the two do not drift into incompatible duplicates.

| Concern | Science core (existing) | Labs (this subpackage) | Relationship |
|---|---|---|---|
| Run contract | `task.py` (task dir + sealed evaluator), `envelope.py` (hash-chained run log) | `contracts.py` JobSpec/JobResult (JSON Schema in `labs/schema/`) | Complementary: envelope records sealed-eval runs; JobSpec dispatches sandboxed jobs. Future: JobResult -> envelope entry |
| Signing | `signing.py` PEM keys, schemes `hmac-sha256-dev` / `ed25519-v1` / `unsigned-dev`; `receipts.py` canonical `dirgha.receipt/v1` + `trust_store.py` key_id/revocation | `labs/receipts.py` raw-key Ed25519 + `payload_sha256` binding; `receipt_bridge.py` compatibility shim | One canonical verifier (`dirgha_science.receipts`) covers canonical, core, Labs, and ContextDesk dialects. Legacy formats stay readable; ingest profile requires Ed25519 from an active trusted key |
| Sandbox | `sandbox.py` Docker sealed-evaluator runner (`SCIENCE_SANDBOX=docker`) | `providers.py` local-process, `providers_cloud.py` fail-closed cloud/opencode | Complementary execution modes; both fail loud, never silently downgrade |
| Loop/lifecycle | `loop.py` agent/worker loop with budgets | `lifecycle.py` LabRun state machine + `scheduler.py` batch fan-out | Labs lifecycle fronts a single experiment; Science loop drives evaluator iterations. No shared state model yet |
| Evidence | `evidence.py` VeriQ evidence packs | `labs/contextdesk/` cited evidence maps + verifier; `labs/fhir_check.py` structural bundle check | Domain evidence (medical synthesis) vs generic packs; FHIR checker mirrors the lite-bundle shape and is NOT the NRCeS validator |
| Deep research | — | `labs/deepresearch.py` loop, `labs/connectors.py` (Europe PMC, arXiv, OpenAlex), `labs/research_cli.py` | `dirgha-science research` verb: fan-out with identity dedupe, verified citations via `contextdesk/verify.py`; see `docs/DEEP-RESEARCH.md` |
| Policy | evaluator env allow-list (`task.py:_clean_env`), trust levels | `policy.py` placement matrix (data_class × provider, fail-closed) | Labs adds data-placement policy Science core does not claim |

## Rules kept

- Science core stays stdlib-only; Labs deps (`pydantic`, `cryptography`)
  live in the `labs` extra and are imported lazily where the code already
  did so (receipts, synthetic fallback validator).
- No network in `verify` paths; Labs cloud providers deny before dispatch
  without credentials and refuse to fake transport.
- Sealed evaluators untouched: nothing in Labs modifies `evaluate.py`
  handling, conformance, or receipt trust levels in core.

## Known gaps (honest)

- Canonical receipt v1, trust store with revocation, strict ingest profile, and frozen cross-format vectors landed. Legacy dialect writers are unchanged (no silent rewrite of history); a `DecisionRecord` writer remains future work.
- JobResult -> RunEnvelope bridging: only the SLURM accounting row is bridged
  (`record_accounting` writes a `cluster_accounting` event); a general
  JobResult -> envelope event is still future work.
- SLURM (`labs/providers_slurm.py`) is tested against faked `sbatch`/`sacct`
  output and a fake clock, because the build host has no SLURM. No run has
  been submitted to a real cluster yet; one real cluster run is the acceptance
  step still open.
- Cloud transports (`runpod`, `daytona`) fail closed; no dispatch.
- FHIR: structural checker only; NRCeS validation is a CI-pinned future step
  (`docs/audits/` in sancho-labs audit, 2026-12-14).
