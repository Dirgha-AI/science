# Dirgha Science — pitch deck outline (investor grade, evidence-backed)

Every number below names its source artifact. No claim without a command.

1. **Title** — Dirgha Science: the trust layer for autonomous discovery.
   "Discovery is funded. Verification is not. We sell the verification."
2. **Problem** — $831M into autonomous labs in 2025 (Periodic $300M seed,
   Lila $550M, CuspAI ~$580M, Edison $70M). 2026 literature: verification
   crisis (arXiv:2608.05179; ICLR'26 benchmark-gaming indistinguishability);
   agents run `--allow yolo` with inherited keys; envelopes unsigned.
3. **Why now** — prize/grant programs (XPrize $5M, NEDO ¥40M/track) now
   score evidence strength (criterion C); enterprise pilots price at
   $25–80k; eval vendors already monetize trust ($50/mo → ~$1k+/mo).
4. **Product demo (live)** — conformance gate → autonomous solves
   (circpack5 0.8181, Grover 0.9996) → tamper a byte → verify FAILS →
   H₂O quantum pack (CCSD −75.0121 Ha, 9.4×10⁷ T est., 508,800 physical
   qubits) → problem board anyone can host/solve.
5. **Architecture** — surfaces (Dirgha CLI/MCP/SDK) → core kit (sealed
   evaluator, signed envelopes, evidence packs, Sakana/Robin/Metriq
   adapters) → Dirgha platform (Lokahi gates, Arniko scan, control plane,
   desktop) → verticals (quantum, robotics MuJoCo, ML).
6. **Moat** — receipts a skeptic can verify offline; budget/policy gates;
   registry-signed problem packs. Competitors ship logs and opinions.
7. **Market** — bottom-up: 39+ funded autonomous-lab startups (Dealroom)
   + quantum software teams + enterprise R&D pilots ($30–80k each).
   Wedge: verification spend follows discovery spend (~5–10% attach).
8. **Business model** — pilots $15–75k fixed · platform $499/mo–$10k/mo ·
   per-run credits · evidence-pack services $7.5–25k. Details: docs/PRICING.md.
9. **Competition** — Sakana (OSS, unsigned), Robin (LLM-ranked, Edison-locked),
   Edison (closed, per-run credits), Co-Scientist (closed, hypothesis-only),
   Periodic/Lila/CuspAI (labs, capex). We are the checkable layer beneath all.
10. **Traction/proof** — 26-test suite green local+cloud+server; 5 sealed
    proof runs (Ed25519 where it matters); real Sakana import (0.9598);
    real Robin ingest (372 candidates); master-session independently audited.
11. **Roadmap** — P1 done · M2 monorepo merge done (M29; 2.1.8 integration M31+) ·
    M4 pilot gate/scan/control-plane shipped in kit; next: desktop
    inspector in-app, first paid pilot, NEDO S-16 consortium.
12. **Ask** — Unitary $4k microgrant (draft ready) + NEDO consortium +
    2 design-partner pilots. Honesty box: not enterprise-ready yet
    (container runner live on server only; desktop UI post-merge) —
    funds buy hardening + wedge, not vapor.
