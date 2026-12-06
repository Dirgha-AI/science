# Dirgha Science — action plan, development roadmap, business plan (6 Dec 2026)

One plan, three tracks. Agents execute without Salik; Salik gates only
signature/send/submit moments (video, pricing finals, publishing).

## 1. Development roadmap (status)
| Milestone | State | Evidence |
|---|---|---|
| M0 P0 foundation | DONE | 4be7d4e/f3fc3df: contract, sealed eval, envelopes, CLI, registry |
| M1 P1 real work | DONE | Loop+budgets, Ed25519, H2O pack (CCSD −75.0121 Ha, 9.4e7 T est., 508,800 phys qubits), packaging proof |
| M2 P2 Dirgha integration | ◐ port merged (M29), delta sync pending | 02ec067 on mlai/science-kit-m2; standalone ahead by scan/sandbox/controlplane/inspector (tests 23–26) |
| M3 P3 interop | DONE | Sakana import (0.9598 sealed), Robin ingest (372, Ed25519), Metriq export, ablations/posthoc |
| M4 P4 pilot-ready | ◐ prep shipped | require_evidence gate, credential scan, env allowlist, Docker runner (live on server), control-plane export, SOW draft |
| M5 P5 ecosystem | ○ queued | Evaluator registry, GitHub Action verifier, standalone extraction on triggers |
| M6 Frontier | ○ queued | Lean-verified circuits, hardware-in-loop, federation |

## 2. Action plan — next 14 days (autonomous)
Block A (sync delta): stage integration/sync-v26/ copies (scan/sandbox/
controlplane/inspector + loop/task/cli deltas) + apply README; prove in
clean cloud venv (pip install . + full suite). No monorepo writes until
M31 integration lands. Gate: staged suite green.
Block B (release evidence): cloud clean-venv wheel build → SHA256 + SBOM
(pip freeze) → docs/RELEASE-EVIDENCE.md. Gate: hashes recorded, wheel installs.
Block C (desktop inspector): implement in desktop app only after M31 merge
(design: docs/DESKTOP-INSPECTOR.md; standalone inspector is the fallback).
Block D (hardening): sandbox default for untrusted tasks in cloud runs;
registry-signed packs required for board submissions (verify in CI-style check).
Salik-gated (unchanged): Unitary video+submit, pilot pricing finals at
signature, any GitHub push/publish, outreach sends, NEDO/XPrize sends.

## 3. Business plan
ICP: (1) quantum/materials startups needing credible resource evidence,
(2) enterprise R&D teams deploying research agents under audit/budget rules,
(3) prize/grant operators as channel, (4) AI platforms embedding verify.
Offer: verifiable evidence — sealed evaluation + signed receipts + evidence
packs any auditor can check offline.
Pricing (working defaults adopted 5 Dec, finals at signature):
pilot anchor $25k fixed (range $15–75k) · platform $499/mo team →
$2.5–10k/mo enterprise · verified-run credits ($25 std / $250 quantum) ·
evidence-pack services $7.5–25k · OSS core free.
Money sequence: services/pilots first (time-to-cash, ≥70% target margin,
compute marginal ≈ $0 on owned cloud/server) → grants parallel
(Unitary $4k, NEDO S-16 consortium) → subscriptions post-merge.
90-day targets (gates, not forecasts): first paid pilot signed;
sync delta merged; v1.0 signed release + SBOM; XPrize-finalist verifier
engagement for Mar-2027 post-award publication window.
Costs: mlai cloud (plan-covered) + dirgha-server (owned); no new infra
spend required to reach first revenue. Main cost driver = Salik/agent time.
Risks: willingness-to-pay unproven until pilot 1; Tinsel quota exhausted
(factory on DeepSeek fallback — quality monitored by master audits);
desktop/port landing depends on M31 outcome (master lane).
