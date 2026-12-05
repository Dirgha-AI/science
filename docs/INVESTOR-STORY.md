# Dirgha Science — investor story, demo & technology stack (5 Dec 2026)

One-liner: **Dirgha builds open runtime, security, and payment infrastructure for enterprise
agents and robots. Dirgha Science extends it to research: autonomous experiments whose evidence
anyone can verify offline — no trust in the runner required.**

## The problem (why now)
Discovery is funded; verification is not. Autonomous labs/agents raised $831M in 2025 alone
(Periodic Labs $300M seed; Lila Sciences $550M total; CuspAI ~$580M; Edison $70M).
The 2026 literature calls the result a verification crisis: claim-verification artifacts lag
code releases (arXiv:2608.05179), the field "cannot distinguish genuine capability from
benchmark gaming" (ICLR 2026), and frontier agents run with shell access and inherited API
keys (`--allow yolo`). Enterprise cannot deploy what it cannot verify, budget, or audit.

## The product
Dirgha Science Kit: task contracts with **sealed evaluators** (hash-pinned before any agent
runs), **hash-chained signed run envelopes**, **offline verification**, enforced budget/policy
gates, and security scanning — shipped as `dirgha science` inside Dirgha, a standalone
`science-kit` package, and MCP tools for any coding agent. Anyone can host problem packs;
Dirgha verifies receipts and maintains the open problems board. Custody stays decentralized.

## Demo script (3 minutes, all live-verified artifacts)
1. **Evaluator integrity:** `science conformance examples/circpack-mini` →
   baseline 0.7854 vs broken −44.91. The checker distinguishes good from bad *before* any run.
2. **Autonomous solved problems:** circpack5 0.7933 → **0.8181**; quantum-grover 0.4727 → **0.9996**
   (k=15 beats textbook k=3 — sealed checker caught what intuition missed). Receipts verify offline.
3. **Tamper moment:** flip one byte in `events.jsonl` → `verify` fails with hash mismatch.
4. **Real quantum numbers (mlai cloud):** H₂O/STO-3G via PySCF — HF −74.9629, MP2 −74.9983,
   CCSD −75.0121 Ha; Jordan-Wigner 1086 Pauli terms / 14 qubits. Produced off-laptop in a
   cloud sandbox via the OpenCode→mlai pattern (skill: `mlai-cloud`).
5. **Open problems board:** `science problems board` — problems anyone can host and any agent can solve.

## Technology stack
```
SURFACES   dirgha science CLI · science-kit binary · MCP tools · SDKs · GitHub Action
CORE       task contract · orchestrator · sealed evaluator runner · signed envelope+receipts
           evidence packs (VeriQ) · adapters (Sakana v3 / Robin / Metriq)
DIRGHA     TokenRouter harness · Lokahi policy (budget/FS/network/human gates, fail-closed)
           Arniko scan gate · control plane (runs/artifacts/approvals/audit/billing/RBAC)
           desktop Science inspector · offline verify (no trust in runner)
VERTICALS  quantum evidence (PySCF/OpenFermion/Qualtran/Azure QRE) · MuJoCo robotics · ML tasks
COMPUTE    laptop coordinator → mlai cloud (heavy) → dirgha-server (CI)   [3-tier, skill: mlai-cloud]
```
Moat: verification receipts competitors don't ship; Dirgha's shipped pilot machinery
(RBAC, audit export, SOW rendering, signed host receipts) reused, not rebuilt.

## Business model & funding motion
Open core (Apache-2.0) → paid pilots for gated, audited deployments (control-plane SOW path
already shipped in Dirgha 2.1.4) → evidence-pack services for quantum/materials teams.
Grants fund the core: Unitary $4k microgrant (draft ready), NEDO S-16 "AI Quantum-Computing
Scientist" consortium (Japan-lead scouting done). Wedge: sell verification to the funded
discovery players and prize finalists — never compete on labs or frontier discovery.

## Roadmap & honesty box
P1 agent loop + real Qualtran/Azure quantum pack · P2 Dirgha gates/desktop/MCP ·
P3 interop proof run · P4 first paid pilot · P5 evaluator ecosystem.
Not enterprise-ready today: Ed25519 signing, sandboxing, packaging/SBOM, Linux CI are
scheduled hardening (docs/ENTERPRISE.md, docs/CONSTRAINTS.md) — stated plainly to investors.
Stage: P0 complete + first autonomous solves + real cloud baseline, all committed locally
(science-kit 4be7d4e → f3fc3df → d3f461a), tests 7/7, master-session independently re-verified.
