<p align="center">
  <img src="docs/assets/dirgha-science-banner-v2.png" alt="Dirgha Science: research runs that anyone can check without trusting the runner" width="100%">
</p>

# Dirgha Science

**A run you can check without trusting the machine that ran it.**

Dirgha Science is the research module of Dirgha. Every agent action gets a rule, an owner, and a receipt. Dirgha is security, control and payment infrastructure for enterprise agents and robots.

This repository is the module's source. It installs as `dirgha-science`, and Dirgha calls it the module `science`.

## What it is

Dirgha Science records research and optimization runs. Each run carries a sealed evaluator, a hash-chained event log and a signed receipt, so a reader can verify the record instead of accepting the runner's report.

A result that arrives as a number in a message is a claim about the machine that produced it. Here the result arrives with the evaluator that scored it, the events in order, and a signature over both.

## What it does

- **Seals the evaluator with the run.** The scoring code is copied into the record at `sealed/evaluate.py` and pinned by SHA-256, so `verify` re-hashes it and a later change to the evaluator cannot silently change an old result.
- **Chains the events.** Each entry commits to the one before it, and Merkle checkpoints make the chain checkable in pieces.
- **Signs the receipt.** Ed25519 (`keygen`, `run --ed25519-key-file`, `verify --pub-key-file` or `--trust-store`) or HMAC as the dev fallback, so verification checks integrity against the key without re-running the task.
- **Checks its own tests.** A task's baseline must pass and a deliberately broken control must fail, which catches an evaluator that scores everything as a pass.
- **Refuses tampered records.** The tamper corpus in `benchmarks/tamper-corpus/` runs 92 tampered run records against the verifier; every case must match its expected verdict.
- **Executes where the data allows.** `dirgha_science.labs` places a job according to a policy that refuses a destination not allowed for that data class. No decision, no run.

## How it works

```text
task + evaluator ──▶ sandboxed run ──▶ hash-chained events
                          │                    │
                          ▼                    ▼
                     baseline vs broken    Merkle checkpoints
                          │                    │
                          └──────┬─────────────┘
                                 ▼
                     signed receipt ──▶ offline verify
```

`dirgha-science verify` checks a run against a key file, a public key or a trust store with no network. The Science Index lists runs beside their receipts, so a reader picks a run and checks it rather than trusting the page it sits on.

An evidence pack attaches supporting material to a run and is validated before it counts: a pack that fails validation is reported as unattested, and the run is still readable as unattested material.

## Install

Python 3.11 or newer. No API key and no GPU for the core CLI.

```bash
git clone https://github.com/Dirgha-AI/science.git
cd science
python -m pip install .
dirgha-science --help
```

Optional extras: `.[signing]` for Ed25519, `.[quantum]` for the quantum toolkits.

## Quick start

```bash
python -c "import os; open('key.bin','wb').write(os.urandom(32))"

dirgha-science conformance examples/circpack-mini     # baseline must pass, broken control must fail
dirgha-science run examples/circpack-mini --out runs --key-file key.bin
dirgha-science verify runs/circpack-mini/<run_id> --key-file key.bin
```

`<run_id>` is the directory `run` prints when it finishes.

Ed25519 signing (the production scheme; HMAC stays as the dev fallback):

```bash
dirgha-science keygen --out-dir keys
dirgha-science run examples/circpack-mini --out runs --ed25519-key-file keys/ed25519_private.pem
dirgha-science verify runs/circpack-mini/<run_id> --pub-key-file keys/ed25519_public.pem --task-dir examples/circpack-mini
```

## Status and roadmap

- **The record layer is shipped; the module is separate.** Dirgha's receipt format and verifier are part of the product, and this repository is the research kit on top of that format.
- **Kit version 0.2.0.dev0.** Ed25519 signing is available in the CLI (`keygen`, `run --ed25519-key-file`, `verify --pub-key-file` or `--trust-store`); HMAC remains the dev fallback. A HMAC signature proves the record was not changed after signing to anyone holding the key; it does not prove who signed to a stranger.
- **Release channel.** Source install from this repository; no PyPI package. The last tagged snapshot is `v0.1.0`; the current tree is `0.2.0.dev0`.
- **Command name.** This repository installs `dirgha-science` over the `dirgha_science` package.
- **Labs runs sandboxed on one host.** Placement is a policy decision on that host, and the tool refuses rather than degrading.
- **Simulation-only pipeline.** The health examples are clinically non-actionable by design.
- **Certification is scheduled.** SOC 2, ISO 27001 and an independent penetration test are scheduled post-pilot milestones.

## Links

- **CLI reference:** run `dirgha-science --help`
- **Receipts and trust:** [`docs/receipts.md`](docs/receipts.md) in the Dirgha repository
- **Security:** email [hello@dirgha.ai](mailto:hello@dirgha.ai) with `SECURITY` in the subject
- **Dirgha:** [github.com/Dirgha-AI/dirgha](https://github.com/Dirgha-AI/dirgha)

Apache-2.0.
