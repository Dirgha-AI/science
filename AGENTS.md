# AGENTS.md — working with Dirgha Science

Guide for AI coding agents (Claude Code, Codex, OpenCode, Cursor, etc.) using or
extending this repository. Human overview: [README.md](README.md). Design:
[docs/SPEC.md](docs/SPEC.md). Milestones/status: [docs/MILESTONES.md](docs/MILESTONES.md).

## Install

```bash
pip install .                       # CLI + core (stdlib only, Python ≥ 3.11)
pip install ".[signing]"            # + Ed25519 receipts (cryptography)
pip install ".[quantum]"            # + PySCF/OpenFermion quantum examples
pip install ".[md]"                 # + OpenMM molecular dynamics adapter
pip install ".[materials]"          # + Materials Project client (needs MP_API_KEY)
# …or from the published tag:
pip install "git+https://github.com/Dirgha-AI/science@v0.1.0"
```

## Golden workflow (CLI)

```bash
python -c "import os; open('key.bin','wb').write(os.urandom(32))"   # local dev key, git-ignored
python -m dirgha_science.cli conformance examples/circpack-mini     # baseline scores, broken fails
python -m dirgha_science.cli run examples/circpack-mini --out runs --key-file key.bin
python -m dirgha_science.cli verify runs/circpack-mini/<run_id> --key-file key.bin
python -m dirgha_science.cli keygen --out-dir keys                  # Ed25519 keypair (PEM)
python -m dirgha_science.cli run examples/circpack-mini --out runs --ed25519-key-file keys/ed25519_private.pem
python -m dirgha_science.cli verify runs/circpack-mini/<run_id> --pub-key-file keys/ed25519_public.pem --task-dir examples/circpack-mini
python -m pytest tests/ -q
```

## Rules that keep results meaningful

1. **Never modify a task's `evaluate.py`** (the sealed evaluator) to make a run
   pass. Its sha256 is pinned in the run manifest; the seal is the point.
2. **Always `verify` before claiming success**, and quote the `trust` level:
   `hmac-verified`, `ed25519-verified`, or `chain-only` (CLI rejects chain-only
   by default — that is intentional). Runs embed the sealed evaluator at
   `sealed/evaluate.py` and `verify` re-hashes it automatically; pass
   `--task-dir` to also re-hash `task.md`, `evaluate.py` and canonical
   `spec.json`. Evidence digests are re-hashed automatically. Old runs without
   an embedded evaluator or digests report `seal`/`evidence` as `unchecked`.
3. **Never commit secrets:** `key.bin`, private keys, `.env` files. Check
   `git status` before committing; `key.bin` is git-ignored.
4. **Conformance first.** If `conformance` fails, fix the task/program — do not
   bypass it. A task whose broken control scores as well as the baseline is a
   broken task, not a passing run.
5. **Relative paths must work.** Evaluator subprocesses run with cwd = task root;
   task roots and program paths are resolved to absolute paths internally
   (`task.py: load_task/run_evaluator`). Don't reintroduce relative-path bugs.

## Layout

| Path | What |
|---|---|
| `dirgha_science/task.py` | Task contract, sealed evaluation, conformance |
| `dirgha_science/envelope.py` | Hash-chained run log + signed receipts (embedded sealed evaluator, `receipt-v2` signature scope), `verify_run` |
| `dirgha_science/signing.py` | Ed25519 keypair/sign/verify (optional `signing` extra) |
| `dirgha_science/receipts.py` | Canonical `dirgha.receipt/v1` schema/signer + one verifier for canonical/core/Labs/ContextDesk receipts, ingest profile, replay guard |
| `benchmarks/tamper-corpus/` | 92 tampered run records with expected verdicts; `run_corpus.py` runs them against the verifier |
| `dirgha_science/trust_store.py` | Trust store: `key_id` -> Ed25519 key, revocation, JSON load/save |
| `dirgha_science/compare.py` | `compare(run_ids, metric)`: verified runs -> delta with a bootstrap interval + signed `dirgha.comparison/v1` record |
| `dirgha_science/evidence.py` | Evidence-pack (VeriQ schema) builders/validators |
| `dirgha_science/loop.py` | Agent/worker loop with budget caps + signed ledger |
| `dirgha_science/bundle.py` | `bundle build|verify` — arXiv submission: hashed figures, claims bound to run ids |
| `dirgha_science/cli.py` | `init/conformance/run/verify/pack/paper/bundle/import-robin/problems` |
| `dirgha_science/interop.py` | Sakana v3 import, Robin ingest, Metriq export |
| `examples/` | Runnable tasks (circpack, circpack5, quantum-grover, quantum-pack, h2o-evidence) |
| `tools/` | Reference drivers (autonomous runs, proof scripts) |
| `integration/` | Monorepo/GitHub-Actions integration staging (not imported at runtime) |
| `docs/` | SPEC, milestones, interop proof, roadmap |

## Library highlights

- Agent loop: `dirgha_science.loop.run_loop(task_dir, worker_name, out_dir, key=…)`
  — deterministic/command workers, step + wall-clock caps, signed budget ledger.
- Ed25519: `dirgha_science.signing.generate_keypair()` → PEM bytes; CLI
  `keygen` writes the pair, `run --ed25519-key-file` signs, and
  `verify --pub-key-file` / `--trust-store` verifies. Library:
  `RunEnvelope.write_receipt(ed25519_key=…)`, `verify_run(..., public_key=…)`.
- Receipt schemes are explicit in `receipt.json` (`hmac-sha256-dev`,
  `ed25519-v1`, `unsigned-dev`) — never silently upgrade/downgrade trust.
  New receipts carry `signature_scope: "receipt-v2"` and sign the canonical
  receipt body (including `issued_at` and `task_id`); legacy receipts without
  the marker still verify over `head_hash`.

## Security notes

- Evaluators are local code execution: trusted tasks only, unless
  `SCIENCE_SANDBOX=docker` is set (see `dirgha_science/sandbox.py`).
- Evaluator env is allow-listed (`task.py: _clean_env`); don't widen it casually.
- No network anywhere in `verify`. Keep it that way.
- MCP verify requires a configured Ed25519 trust root (`SCIENCE_PUBKEY_FILE`
  or `--pubkey`); the inspector takes `--pubkey`. Never trust a pubkey stored
  inside a run directory.

## Making changes

1. Run `python -m pytest tests/ -q` before and after.
2. New examples need: `task.md`, `spec.json`, sealed `evaluate.py`,
   `program_0/`, and a `broken_program/` that fails conformance.
3. Keep the README quickstart runnable — every command in it is tested.
