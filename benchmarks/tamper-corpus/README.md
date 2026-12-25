# Tamper corpus — Dirgha Science run records

Run records with known tampering, each with the verdict the offline verifier
must return. The corpus answers one buyer question: **if someone edits a run
record after the fact, does `verify` refuse it?**

The corpus builds a small sealed task, produces clean HMAC and Ed25519 runs
(plus a loop run with several evidence files, an unsigned run, a legacy run and
canonical/legacy receipts), then derives one tampered copy per case and runs
the verifier against it. Every case's expected verdict lives in
[`cases.json`](cases.json); the corpus passes only when every actual verdict
matches its expectation.

## Run it

```bash
python3 benchmarks/tamper-corpus/run_corpus.py            # run + summary
python3 benchmarks/tamper-corpus/run_corpus.py --write    # also write results.json/results.md
python3 benchmarks/tamper-corpus/run_corpus.py --json     # print the full JSON report
```

No network, no wall-clock timestamps and no absolute paths in the report, so a
run at the same commit is byte-identical. `tests/test_tamper_corpus.py` runs
the corpus in CI and checks the committed `results.json` is current.

## What is covered

| Category | Cases | What is tampered |
|---|---:|---|
| `clean` | 6 | Controls: clean HMAC run, clean Ed25519 run (CLI `--ed25519-key-file`), trust-store verify, loop run, reformatted spec (must still pass), unsigned chain-only run |
| `events` | 12 | Modified output score, renamed event type, edited budget, deleted / reordered / appended / truncated / duplicated / invalid-JSON events, edited `prev_hash`, swapped event hashes, missing `events.jsonl` |
| `manifest` | 6 | Edited agent, swapped `evaluator_sha256`, manifest swapped from another run, missing / invalid manifest, injected score field |
| `receipt` | 19 | Swapped `head_hash`, bit-flipped HMAC and Ed25519 signatures, removed signature, scheme downgrade, swapped receipt, replayed receipt into another run, missing / invalid receipt, edited `last_seq` / `issued_at` / `task_id`, unsigned downgrade, wrong HMAC key, wrong Ed25519 key, cross-scheme key, revoked key, unknown `key_id` |
| `evidence` | 8 | Modified, swapped, deleted, truncated and reordered evidence files; path traversal; legacy event without digest (unchecked); malformed digest |
| `seal` | 8 | Evaluator re-hash: task `evaluate.py` modified/deleted, `task.md` / `spec.json` modified, embedded `sealed/evaluate.py` modified/deleted, manifest missing the evaluator pin, legacy run without an embedded evaluator (unchecked) |
| `canonical-receipt` | 12 | Canonical `dirgha.receipt/v1`: valid, tampered payload/signature, wrong key, unknown `key_id`, revoked key, embedded public key, replay guard, expected binding mismatch, ingest profile rejecting HMAC/unsigned and requiring a trust store |
| `legacy-receipt` | 11 | Frozen Labs, ContextDesk and core receipts: valid, tampered payload, swapped `head_hash`, wrong HMAC key, unsigned, untrusted embedded key, revoked key |
| `cli` | 10 | `dirgha-science verify` exit codes and output for clean HMAC/Ed25519 runs, tampered run, unsigned (rejected and `--allow-untrusted`), wrong public key, evaluator seal failure, embedded evaluator tamper, trust store, revoked key |

## How a case is defined

`cases.json` holds the case id, category, description and expected verdict.
`run_corpus.py` holds one mutation function per case id in `MUTATIONS`; the
runner refuses to run if the two sets differ. Expected verdict keys:

- `ok`, `trust`, `seal`, `evidence` — exact fields of the verify report;
- `errors_include` — every substring must appear in the joined error list;
- `stdout_include` — every substring must appear in CLI stdout;
- `reason`, `format`, `first_ok` — receipt verifier fields;
- `exit_code` — CLI exit code.

To add a case: add the entry to `cases.json` and the matching function to
`MUTATIONS`, then run `run_corpus.py --write`.

## What the corpus closed

Building the corpus exposed three gaps that are now fixed in the verifier:

1. **Receipt metadata was not signed.** Core receipts signed `head_hash` only,
   so editing `issued_at` or `task_id` in `receipt.json` still verified. New
   receipts carry `signature_scope: "receipt-v2"` and sign the canonical receipt
   body (all fields except the signature); legacy receipts without the marker
   keep verifying the old way. `verify_run` also cross-checks `receipt.task_id`
   against the manifest.
2. **The evaluator was not re-hashable from the run record alone.** Runs now
   embed the sealed evaluator at `sealed/evaluate.py` and pin it in the manifest
   (`sealed_evaluator`); `verify` re-hashes it automatically and fails closed if
   it is modified or missing. `verify --task-dir` still re-hashes the live
   `task.md`, `evaluate.py` and canonical `spec.json`.
3. **A receipt missing its `signature` key was reported as `unknown_format`.**
   Core detection now keys on `scheme` + `head_hash`, so a missing signature is
   named `malformed_core_receipt`.

## Recorded result

[`results.json`](results.json) and [`results.md`](results.md) hold the recorded
run: **92 cases, 92 matched expected verdict, 0 mismatched.**
