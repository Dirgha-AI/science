<p align="center">
  <img src="docs/assets/dirgha-science-banner-v2.png" alt="Dirgha Science: verifiable research runs, from sealed evaluation to offline verification" width="100%">
</p>

# Dirgha Science

<p align="center">
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/License-Apache_2.0-blue.svg" alt="Apache 2.0 license">
  </a>
  <a href="https://www.python.org/">
    <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python 3.11+">
  </a>
  <a href="https://github.com/Dirgha-AI/science/tags">
    <img src="https://img.shields.io/github/v/tag/Dirgha-AI/science?label=version" alt="Current version">
  </a>
</p>

## Research you can check

Dirgha Science records research and optimization runs. Each run carries a
sealed evaluator, a hash-chained log, and a signed receipt. Anyone can
verify the record. Nobody has to trust the runner's report. Science is the
record layer under Sancho, Dirgha's medical platform for doctors, clinics,
and hospitals. The core CLI needs Python 3.11+ only. No API key. No GPU.

Labs (`dirgha_science.labs`) executes jobs in a sandbox. A placement policy
decides where each job may run. The policy refuses a job when the
destination is not allowed for that data class. Fail-closed means exactly
that: no decision, no run.

One measured result. A single request over a medical literature corpus used
1,521,736 input tokens. A deterministic verifier re-checked every quote:
10 kept, 2 corrected, 1 dropped. Cost through OpenCode: $0. The
medical-evidence and lab-simulation conformance baselines score 1.0. Their
broken controls score 0.0. Run them yourself:

```bash
git clone https://github.com/Dirgha-AI/science.git && cd science
python -m pip install .
dirgha-science conformance examples/circpack-mini
dirgha-science conformance examples/medical-evidence
```

Verification checks the recorded run envelope. It does not prove a result
is scientifically correct. The evidence pipeline is simulation-only. It is
not a medical device and makes no diagnosis.

**Start here: three doors into this repo.**

1. **Core Science** (below): sealed evaluators, conformance, signed run
   envelopes. Stdlib-only, no API key: `dirgha-science conformance examples/circpack-mini`.
2. **Labs execution** (`dirgha_science.labs`, section below): sandboxed jobs
   under placement policy, single-request evidence synthesis with SubQ Savant.
   Try it: `dirgha-science conformance examples/medical-evidence` and
   `... examples/lab-simulation` (baselines score 1.0; broken controls 0.0).
3. **The full story**: demo script (`docs/DEMO-SCRIPT.md`), showcase
   proposal (`docs/SHOWCASE.md`), parity plan (`docs/PARITY-PLAN.md`),
   master plan (`docs/MASTER-PLAN.md`).
4. **The AI Training Index** ([`index/`](index/README.md)): a link-verified
   catalogue of 583 libraries, trainers, recipes, datasets, reports and
   benchmarks for training AI models across LLM, small/tool-use, audio,
   vision/video and computer-use/VLA work, plus section 07 for inference
   engineering (serving engines, kernels, quantization, speculative decoding,
   KV cache and related tooling).


## Science Index

The [AI Training Index](index/README.md) is a resource, not a claim that any
listed method works: **583 entries** across seven sections, **394 unique
GitHub repositories** all resolved with the GitHub API (training sections on
2026-12-20, inference-engineering section 07 on 2026-12-21), and **0 dead
links**. Each row carries a URL, a type, one factual line and the star count
from the verification date; `index/entries.json` is the machine-readable data
and `index/link-check.json` is the dated proof. Every GitHub entry is pinned to
its HEAD commit in `index/snapshots/manifest.jsonl`. Refresh or check it with
`python index/build_lists.py` and `python index/build_lists.py --check`.


## What a run records

Each run directory contains:

- `manifest.json`: task, evaluator, and specification hashes, plus agent and model metadata
- `events.jsonl`: hash-chained records for conformance, evaluations, evidence attachments, and budget metadata
- `receipt.json`: the manifest hash, chain head, final sequence number, and optional signature
- `evidence/`: optional evidence packs and generated run artifacts

The evaluator seal is a recorded SHA-256 hash. It identifies the evaluator loaded for the run. It does not prevent file modification. `verify --task-dir <task>` re-hashes `task.md`, `evaluate.py`, and `spec.json` exactly as `load_task` pins them and compares them with the manifest.

New runs record `sha256` and `bytes` in each `evidence_attached` event. `verify` re-hashes those files. Old runs without digests report `evidence: "unchecked"`; without `--task-dir`, `seal` also reports `"unchecked"`. Missing or mismatched files fail closed.

## Install and run

```bash
git clone https://github.com/Dirgha-AI/science.git
cd science

python -m pip install .

python -c "import os; open('key.bin','wb').write(os.urandom(32))"

dirgha-science conformance examples/circpack-mini
dirgha-science run examples/circpack-mini --out runs --key-file key.bin
dirgha-science verify runs/circpack-mini/replace_with_run_id --key-file key.bin
```

Replace `replace_with_run_id` with the run directory printed by `dirgha-science run`.

The `run` command evaluates the baseline program after conformance and records a receipt. It does not run an autonomous agent. Use the Python `run_loop` API for iterative attempts.

## Receipt trust

`verify` reports one of three trust levels:

| Trust level | Meaning |
|---|---|
| `hmac-verified` | The receipt signature matches the shared HMAC-SHA256 key. Intended for local development. |
| `ed25519-verified` | The receipt signature matches the supplied Ed25519 public key. Available through the `signing` extra. |
| `chain-only` | The hash chain is intact, but no signature was verified. The CLI exits nonzero unless `--allow-untrusted` is passed. |

Without a key, runs use the `unsigned-dev` receipt scheme.

`verify` checks the manifest hash, event sequence, chain links, per-record hashes, receipt head, final sequence number, and signature when a key is supplied. It also re-hashes pinned evidence files and, with `--task-dir`, the task/evaluator/spec seal. It does not rerun the evaluator, validate the meaning of evidence contents, or prove that the recorded claims are true.

### Canonical receipts and the trust store

`dirgha_science.receipts` defines one canonical receipt schema (`dirgha.receipt/v1`, JSON Schema in `dirgha_science/schema/receipt.schema.json`) and one offline verifier for canonical, core, Labs, and ContextDesk receipts. A canonical receipt carries `schema`, `kind`, `key_id`, `algorithm`, `payload`, `payload_sha256`, `issued_at`, `nonce`, and `signature`. It never embeds a public key.

The trust store (`dirgha_science.trust_store`, schema `dirgha_science/schema/trust-store.schema.json`) maps `key_id` to a raw Ed25519 public key and records revocation explicitly. Verification resolves the key through the store, so a revoked key fails with `key_revoked` instead of being accepted. Legacy receipts with embedded keys are matched against registered store keys; the embedded key is never trusted on its own.

The strict ingest profile (`verify_for_ingest` or `profile="ingest"`) requires an Ed25519 signature from an active trusted key. It rejects HMAC-only (`hmac_not_allowed`) and unsigned/chain-only (`chain_only_not_allowed`) receipts, and a `ReplayGuard` rejects a second acceptance of the same receipt. Frozen cross-format vectors live in `tests/fixtures/receipts/vectors.json`.

`dirgha-science verify <run> --trust-store trust.json` verifies a core run receipt against a trust store. The legacy `--key-file` and `--pub-key-file` paths still work.

## Tasks and conformance

A task directory contains:

- `task.md`: goal, rubric, and editable files
- `spec.json`: metric, direction, budgets, and metadata
- `evaluate.py`: sealed evaluator
- `program_0/`: baseline program
- `broken_program/`: negative control

Conformance requires the baseline to run and produce a score. The broken control must fail or score worse. A task that fails conformance does not run.

## Labs: sovereign sandbox execution (`dirgha_science.labs`)

Science records and verifies runs. **Labs executes them**, under a
placement policy, in a sandbox, with the same signed-receipt discipline,
and includes the Context Desk engine for whole-corpus medical evidence
synthesis.

```python
from dirgha_science.labs.contracts import JobSpec, DataClass
from dirgha_science.labs.policy import decide
from dirgha_science.labs.scheduler import run_batch
from dirgha_science.labs.providers import LocalProcessProvider

spec = JobSpec(job_id="j1", tool="echo", image_digest="sha256:local",
               inputs=["hello"], data_class=DataClass.PUBLIC)
decision = decide(provider="local-process", data_class="public")  # fail-closed
results = run_batch([spec], LocalProcessProvider(), max_parallel=4)
```

**How SubQ Savant is used (Labs evidence pipeline).** The vendored Context
Desk (`dirgha_science/labs/contextdesk/`) sends an open-access literature
corpus, up to the model's verified ceiling (7,055 of 11,166 records in the
measured PCOS run), in **one** SubQ Savant request through the OpenCode CLI
(`opencode/subq-savant-1.4-free`, no API key). There is no chunking and no
RAG. It returns a cited evidence map. A deterministic verifier then
re-checks every quote verbatim (keep / correct / drop) before anything is
accepted; failed runs are persisted as artifacts. Measured on the PCOS
corpus: **1,521,736 input tokens in a single request**, verifier-approved
(10 kept, 2 corrected, 1 dropped), $0 through OpenCode. The evidence
pipeline is simulation-only and clinically non-actionable by design: not a
medical device, no diagnosis, fictional composite dossiers only.

Install the Labs extra with `pip install ".[labs]"`. Design, primitives
mapping against Science core, and limits: `docs/LABS.md`. Demo script:
`docs/DEMO-SCRIPT.md`; showcase proposal: `docs/SHOWCASE.md`. Supporting
material for the recorded hero run lives in [`demo/`](demo/README.md):
the output map, the offline replay, and the honest limits.

## Evidence packs

`dirgha-science pack` validates a structured evidence pack before attaching it to a task or run.

A pack requires a classical baseline, resource estimates, physical assumptions with named sources, a non-empty limitations list, and claims that cite evidence references.

Validation is structural. It checks that the pack is complete enough for a third party to inspect. It does not establish that the numbers or claims are true. Evidence-pack validation and run-envelope verification are separate checks.

## Security

Evaluators execute local Python code. The default CLI execution path is not a sandbox. Run only trusted tasks unless you enable container isolation.

Evaluator subprocesses use an allow-listed environment, run with the task root as their working directory, and have a timeout.

Set `SCIENCE_SANDBOX=docker` to run evaluators in a container. Docker mode disables network access and mounts the task and program directories read-only. It requires Docker and an image containing the task dependencies.

Verification reads local run files and makes no network requests.

## Library and agents

The Python API provides `run_loop` for iterative evaluation with deterministic or command-based workers, step and wall-clock budgets, optional Ed25519 receipts, and interoperability adapters.

See [AGENTS.md](AGENTS.md) for the agent workflow and repository layout. See [docs/INTEROP-PROOF.md](docs/INTEROP-PROOF.md) for interoperability notes and proof-run limitations. See [docs/EXTERNAL-REVIEW.md](docs/EXTERNAL-REVIEW.md) for anchoring, the signed release/SBOM pack, and the docs truth pass.

## Examples

| Example | What it shows |
|---|---|
| `examples/circpack-mini` | Circle packing with sealed scoring and a π/4 baseline |
| `examples/circpack5` | A larger circle-packing optimization |
| `examples/quantum-grover` | Optimal Grover iterations for N=16 |
| `examples/quantum-pack` | Structural validation of a quantum-chemistry evidence pack |
| `examples/h2o-evidence` | Evidence-pack validation wired into task evaluation |
| `examples/medical-evidence` | Labs evidence synthesis conformance (baseline 1.0, broken 0.0) |
| `examples/lab-simulation` | Simulated wet-lab loop conformance (baseline 1.0, broken 0.0) |
| `examples/medical-imaging` | Imaging task-pack conformance (baseline 1.0, broken 0.0) |

## CLI reference

```text
dirgha-science init <dir> --task-id <id>          scaffold a new task folder
dirgha-science conformance <task>                 baseline must pass, broken must fail
dirgha-science run <task> --out runs --key-file key.bin [--agent A --model M]
dirgha-science verify <run> [--key-file K | --pub-key-file P | --trust-store S] [--task-dir T] [--allow-untrusted]
dirgha-science pack <input.json> --into <run>     validate + attach an evidence pack
dirgha-science paper <run>                        render a run report
dirgha-science import-robin <src> --out runs      ingest Robin output into a sealed envelope
dirgha-science problems list | board | sign       open-problems registry tooling
dirgha-science anchor create|verify               offline anchor proofs (bundle hash bound)
dirgha-science release build|verify               signed release pack + SBOM + review checklist
dirgha-science bundle build <spec> --out <dir>    arXiv submission: hashed figures, run-cited claims
dirgha-science bundle verify <dir>                re-check figure/source hashes and claim bindings
dirgha-science truth-pass                         flag stale/blocked/medical/GxP doc claims
dirgha-science research <question> [--connector NAME ...] [--subquestion TEXT ...]
                          [--synthesis-json FILE | --synth-cmd CMD] [--out DIR]
                                                  deep research: live connectors, dedupe, verified citations
```

`research` exits 0 when every citation verified, 2 when synthesis is deferred
(`awaiting_synthesis`, prompt written to `--out`), 1 on bad input and 3 when a
run cannot be verified. Design, dedupe rule and limits: `docs/DEEP-RESEARCH.md`.

`bundle` exits 0 when the bundle was built or verified, 1 on bad input and 4 on
a refusal — a named reason says what is unbacked and nothing is written. The
manifest shape, the claim marker contract and the refusal codes:
`docs/ARXIV-BUNDLE.md`.

## Development

```bash
python -m pytest tests/ -q
python -m pip install ".[signing]"
python -m pip install ".[quantum]"
```

The `signing` extra enables Ed25519 receipts. The `quantum` extra installs dependencies for the quantum examples.

Measured 2026-12-15: `tests/labs` ran 844 passed, 9 skipped (853 collected).

## Status and design

See:

- [CHANGELOG.md](CHANGELOG.md) for version history
- [docs/MILESTONES.md](docs/MILESTONES.md) for implementation status
- [docs/SPEC.md](docs/SPEC.md) for the task, envelope, and evidence-pack specifications

## Contributing

Contributions are welcome. New examples need a baseline, a broken-program negative control, and a task that passes conformance.

Run the test suite and include a `verify` transcript for any example you add.

For collaborations and feedback, message [@salik on X](https://x.com/salik).

## License

Apache-2.0. See [LICENSE](LICENSE).
