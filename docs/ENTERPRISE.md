# Enterprise readiness — honest assessment (5 Dec 2026)

Verdict: **NOT enterprise-ready.** Design-partner / internal-pilot ready.
Core Dirgha (v2.1.4) has pilot machinery; the science kit does not yet use it.

| Dimension | State | Gap → fix (phase) |
|---|---|---|
| Packaging | source-only Python, stdlib | wheel/sdist + pinned deps, versioned releases (P1) |
| Signing | HMAC dev scheme, shared-secret file | Ed25519 keys, key custody/rotation, signature in receipts (P1–P2) |
| Sandbox | none — evaluators run local code | Lokahi policy + container/VM isolation for untrusted tasks (P2) |
| Policy/budget | budget events recorded, not enforced | Fail-closed enforcement: tokens/usd/wallclock caps (P2) |
| Security scanning | none | Arniko gate on agent code/data pre-exec + pre-publish (P2) |
| Identity/RBAC/audit | none in kit | Map to control plane runs/artifacts/approvals/traces/billing (P2–P4) |
| Reproducibility | hashes+seeds+chain ✓; env pins partial | Pin python/deps/interpreter in manifest; clean-clone CI (P1) |
| Testing | 7 unit/conformance tests, Windows local | Linux CI on dirgha-server, tamper/property/interop suites (P1+) |
| Docs/support | README+spec | Ops runbook, upgrade policy, support/SLA tiers (P4) |
| Compliance/privacy | local-first, Apache-2.0 ✓ | SBOM + signed releases; data-retention controls (P4) |
| Observability | events.jsonl | Metrics export, cost dashboards via control plane (P4) |

## Test plan (how we prove it, continuously)
1. Unit: contract/envelope/evidence validation (exists).
2. Conformance: every shipped task passes baseline/broken controls (exists; gate in CI).
3. Tamper suite: flip bytes in manifest/events/receipt/evidence → verify must fail (exists for events; extend to all files, P1).
4. Security: overspend budget → run blocked; unscanned program → blocked; network-off verify (P2).
5. Interop: unmodified Sakana-v3 circpack task imports+runs+verifies; Metriq export validates (P3).
6. Soak: 100-run loop on circpack5/grover, zero verify failures, budget ledger reconciles (P1).
7. Clean-room: fresh machine/clone, one-command reproduction of proof run receipt (P1 gate).
8. Enterprise pilot: RBAC denial tests, audit export replay, SOW-scoped run (P4).
