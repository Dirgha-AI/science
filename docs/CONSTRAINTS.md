# Constraints & flags log (append-only)

Process rule: every constraint hit during autonomous work is recorded here with
date, impact, and mitigation. Flags are reported to the master session, not buried.

## 2026-12-05 — P0 autonomous run
1. **Evidence schema is quantum-shaped.** `evidence.py` requires resources/physical sections;
   geometry tasks (circpack) can't produce a valid pack. Impact: driver attaches
   `solver-result.json` instead of a validated pack. Fix (P1): generalise pack sections
   to `sections: {name: {...}}` with per-domain validators, keep quantum as one profile.
2. **Dev signing only.** Receipts use HMAC-SHA256 with a local key file (shared secret ≠
   Ed25519). Impact: third-party verification requires sharing the secret — unacceptable
   for public receipts. Fix (P1): Ed25519 (`cryptography` or pure-Python implementation),
   public-key verification, key-id in receipt.
3. **No sandbox.** Sealed evaluators and programs execute as local subprocesses.
   Impact: untrusted task packs are code execution. Fix (P2): Lokahi policy + container
   runner; until then: trusted tasks only (documented in README/SPEC).
4. **Agent-less budget zeros.** P0 driver workers are deterministic; ledger honestly records
   tokens=0/usd=0. Impact: budget enforcement unproven until LLM agent adapter lands (P1).
5. **Seal covers evaluate.py only.** task.md/spec hashes are in the manifest but the
   *seal* concept binds evaluator. Impact: spec tampering changes spec_hash (detected at
   verify vs receipt) — acceptable, but document that verify compares against receipt,
   not against a trusted registry. Fix (P3): registry-signed task packs.
6. **Replica scoring in solvers.** Search guided by copied scoring math; sealed evaluator
   authoritative at record time. Impact: replica/sealed divergence would surface as
   sealed_best_score mismatch — driver records both, paper states limitation.
