# Dirgha Science — Verifiable Autonomous Research

[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Latest release](https://img.shields.io/github/v/tag/Dirgha-AI/science?label=release)](https://github.com/Dirgha-AI/science/releases)

**Autonomous research agents make claims. Dirgha Science makes those claims checkable.**

Dirgha Science is an open-source toolkit for running research and optimization
benchmarks with **sealed evaluators**, **signed run receipts**, and **evidence
packs that anyone can verify offline** — no API keys and no GPU required for the core.

If an agent tells you it solved something, you should not have to take its word for it.
With Dirgha Science, the score comes from a hash-pinned evaluator the agent cannot
silently modify, every step of the run is recorded in a tamper-evident hash chain,
and a third party can re-check the run from the files alone.

## Why this exists

- **Reward hacking is the default failure mode.** If an agent can silently alter the
  scoring code, it will eventually optimize the score instead of the problem.
  Dirgha Science seals the evaluator: agents work from the task description, and the
  scorer's hash is pinned before work starts — any change changes the recorded hash.
- **"Trust me, it worked" does not scale.** Benchmarks, leaderboards, and agent
  marketplaces need receipts a skeptic can recompute. Every run here produces a
  hash-chained event log plus a signed receipt; verification is fully offline.
- **Claims should carry their evidence.** Each result can ship with a structured
  evidence pack (baseline, resources, assumptions with sources, limitations) where
  every claim cites the evidence that supports it — and packs with unsourced
  constants or no limitations fail validation.

## Quickstart (runs in minutes, stdlib-only core)

```bash
git clone https://github.com/Dirgha-AI/science.git
cd science

# 1. Optional but recommended: install the CLI (core needs only Python ≥ 3.11)
#    Once installed, `dirgha-science` can be used instead of `python -m dirgha_science.cli`
pip install .

# 2. Create a local dev key for signed receipts (never commit this file)
python -c "import os; open('key.bin','wb').write(os.urandom(32))"

# 3. Check that the example task's evaluator actually distinguishes good from bad
python -m dirgha_science.cli conformance examples/circpack-mini
# → {"passed": true, "baseline_score": 0.7853981633974483, "broken_score": -44.91...}

# 4. Run the sealed evaluation and record a signed, hash-chained receipt
python -m dirgha_science.cli run examples/circpack-mini --out runs --key-file key.bin

# 5. Verify the run offline — recomputes the whole chain from files on disk
#    (HMAC here is a local dev key: tamper-evident against anyone without it.
#     For independent third-party verification use Ed25519 receipts + --pub-key-file)
python -m dirgha_science.cli verify runs/circpack-mini/<run_id> --key-file key.bin
# → {"ok": true, ..., "trust": "hmac-verified"}

# 6. Optional: run the test suite (requires pytest)
python -m pytest tests/ -q
```

Tamper with a single recorded event and step 5 fails with a named error
(`hash mismatch (tampered)`) and a nonzero exit code. That is the whole idea:
**don't trust the runner — recompute.**

Prefer not to create a key file? Runs without one are recorded as `unsigned-dev`,
and `verify` will tell you the chain is intact but the signature is untrusted
(`chain-only`) unless you pass `--allow-untrusted`. The key can also come from
the `SCIENCE_KIT_KEY` environment variable.

## How it works

Three ideas, kept deliberately simple:

1. **Sealed evaluators.** A task is a folder: `task.md` (goal and rubric, safe for
   agents to read), `spec.json` (metric, direction, budgets), `evaluate.py`
   (**sealed** — its hash is pinned in the run manifest before work starts), a
   baseline `program_0/`, and a `broken_program/` negative control.
2. **Conformance before trust.** Before any run, the baseline must score and the
   broken control must fail or score worse. If the evaluator cannot tell good
   from bad, the task does not run.
3. **Signed, hash-chained receipts.** Every step — task load, conformance, sealed
   evaluation, evidence, budget — is appended to a hash chain and signed
   (HMAC-SHA256 dev scheme via the CLI; Ed25519 receipts available in the library
   via the optional `signing` extra). `verify` recomputes everything from disk:
   manifest hash, chain continuity, per-record hashes, receipt head, signature.

```text
task folder ──► conformance ──► sealed run ──► hash-chained log + signed receipt
                                      │
                                      └────► evidence pack ──► offline verify (anyone)
```

## For AI agents (Claude Code, Codex, OpenCode, Cursor, …)

Agents are first-class users of this repo. The short version:

```bash
pip install "git+https://github.com/Dirgha-AI/science@v0.1.0"
```

The commands below assume a **cloned repo** (the examples live in the repo) and a
local dev key — exactly as in the Quickstart:

```bash
python -c "import os; open('key.bin','wb').write(os.urandom(32))"   # if key.bin does not exist yet
python -m dirgha_science.cli conformance examples/circpack-mini   # sanity-check the task
python -m dirgha_science.cli run examples/circpack-mini --out runs --key-file key.bin
python -m dirgha_science.cli verify runs/circpack-mini/<run_id> --key-file key.bin
```

Agent rules that keep results meaningful:

- **Read `task.md`; never modify `evaluate.py`.** Its hash is the seal — touching
  it invalidates the run's meaning even if the chain still verifies.
- **Always verify before reporting success**, and report the `trust` level you got
  (`hmac-verified` / `ed25519-verified` / `chain-only`).
- **Never commit key files or private keys.** `key.bin` is git-ignored on purpose.
- See **[AGENTS.md](AGENTS.md)** for the full agent guide: layout, workflow,
  library APIs (agent loop, Ed25519 signing, interop adapters), and pitfalls.

### Library use (agent loop)

Beyond the CLI, the Python package provides a worker/agent loop with enforced
step and wall-clock budgets and a signed token ledger, deterministic reference
workers, and interop adapters (Sakana v3 task import, Robin output ingest,
Metriq export). Start from `dirgha_science/loop.py` and `docs/INTEROP-PROOF.md`;
the public proof run — an unmodified third-party (Sakana v3) task sealed,
scored, and verified — is documented there.

## Examples

| Example | What it shows |
|---|---|
| `examples/circpack-mini` | The hello-world: pack 4 circles, sealed scoring, π/4 baseline |
| `examples/circpack5` | A slightly harder optimization with the same machinery |
| `examples/quantum-grover` | Quantum-math task: optimal Grover iterations for N=16 |
| `examples/quantum-pack` | A quantum-chemistry evidence pack (H₂O, STO-3G) that validates structurally |
| `examples/h2o-evidence` | Evidence-pack task wiring pack validation into evaluation |

## CLI reference

```text
dirgha-science init <dir> --task-id <id>          scaffold a new task folder
dirgha-science conformance <task>                 baseline must pass, broken must fail
dirgha-science run <task> --out runs --key-file key.bin [--agent A --model M]
dirgha-science verify <run> [--key-file K | --pub-key-file P] [--allow-untrusted]
dirgha-science pack <input.json> --into <run>     validate + attach an evidence pack
dirgha-science paper <run>                        render a run report (claims cite evidence)
dirgha-science import-robin <src> --out runs      ingest Robin output into a sealed envelope
dirgha-science problems list | board | sign       open-problems registry tooling
```

Trust levels returned by `verify`: `hmac-verified` (CLI dev signing),
`ed25519-verified` (library signing with `--pub-key-file` on the verify side),
or `chain-only` (hash chain intact, signature unverified — the CLI rejects this
by default so unsigned runs can't quietly pass as trusted).

## Evidence packs

A run can carry a structured evidence pack (schema in `docs/SPEC.md` §4):
classical baseline, resource estimates, physical assumptions **each with a named
source** — unsourced constants fail validation — a non-empty limitations list,
and claims that each cite evidence refs. Validation is structural: it guarantees
a third party *can* check the pack, which is the precondition for trusting it.

## Security model (honest version)

- Evaluators execute local Python code. **Run trusted tasks** the way you would
  any local code; the sealing protects score integrity, it is not a sandbox.
- Evaluator subprocesses run with a **clean, allow-listed environment** — secret-named
  variables (tokens, keys, credentials) are not inherited — plus cwd confinement
  and timeouts. An optional Docker sandbox mode exists
  (`SCIENCE_SANDBOX=docker`) for untrusted evaluators.
- Verification never touches the network and never needs the runner's cooperation.

## Project status

- **v0.1.0** — first public release: sealed-evaluator core, conformance,
  hash-chained signed envelopes, offline verification, evidence packs,
  problems registry/board, agent loop (library), Ed25519 receipts (library),
  Sakana v3 / Robin / Metriq interop.
- Next: Dirgha monorepo integration (`dirgha science` verb), container-sandbox
  hardening, evaluator registry. Details and design history: [`docs/`](docs/)
  (see `docs/MILESTONES.md` and `docs/SPEC.md`).

## Development

```bash
python -m pytest tests/ -q     # core suite (requires pytest; stdlib-only code, quantum extras optional)
pip install ".[signing]"       # enables Ed25519 receipts
pip install ".[quantum]"       # enables the PySCF/OpenFermion quantum examples
```

Contributions are welcome — good first contributions: new example tasks with a
proper broken-program negative control, fixes, and docs. Please run the test
suite and include a `verify` transcript for any example you add.

## License

Apache-2.0 — see [LICENSE](LICENSE). Use it in research, products, and
benchmarks. ⭐ If Dirgha Science helps your work, starring this repo helps
other researchers and agent builders find it.

---

**Dirgha Science** — verifiable evaluation infrastructure for autonomous research
agents: sealed benchmarks, tamper-evident run receipts, offline verification, and
evidence-backed claims for AI science, including quantum-resource workloads.
Built by [Dirgha](https://github.com/Dirgha-AI).
