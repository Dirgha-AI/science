# Dirgha Science — ICP, offer & pricing models (research 5 Dec 2026)

Status: Working defaults adopted by master session 5 Dec 2026 (reversible;
final numbers set at pilot signature). Market comps sourced in appendix.

## What we sell (one line)
Verifiable evidence for autonomous research: sealed evaluation, signed run
receipts, and evidence packs (classical baseline + quantum resource counts +
assumptions) that investors, judges, and auditors can check offline.

## ICP (in priority order)
| Segment | Pain | Budget signal | First offer |
|---|---|---|---|
| Quantum/materials startups (seed–Series B) | Investors/prizes demand credible resource estimates; TRL-2 teams can't produce criterion-C evidence | Grant/fundraise budgets; XPrize/NEDO deadlines | Evidence-pack service + pilot |
| Enterprise R&D teams (pharma/materials/energy) | Research agents run unaudited, unbounded budgets, no provenance | Innovation/compliance budgets; pilots $30–80k typical | Design-partner pilot → platform |
| Prize/grant operators (XPRIZE, NEDO, Wellcome-style) | Verifying many submissions' claims at scale | Program budgets (partner channel, not direct sale first) | Verification partner / conformance kit |
| AI platform teams | Need trust layer for agent outputs (compliance) | Eval/observability spend ($50/mo self-serve → ~$1k+/mo enterprise) | Embedded verify API/MCP |

Anti-ICP: wet-lab hardware companies (capex, not software buyers);
academic labs with zero budget (OSS free tier serves them).

## Market price anchors (researched)
- AI PoC/pilot: $25k–$80k typical, 4–8 wks (Master of Code); enterprise
  pilots $30–80k, 6–10 wks; fixed-price pilots $35–75k (Ovidius).
- AI eval/observability: Arize AX Pro $50/mo self-serve (50k spans);
  enterprise contracts reported ~$60–98k/yr (Vendr); Galileo/Splunk from
  $100/mo per 1.2M spans. Edison (science agent): $200/mo, 650 credits,
  ~200 credits/run (Endpoints).
- Lab software: Revvity Signals $1,325–1,425/user/yr; LabArchives
  $330–675/user/yr; Benchling enterprise quote-only.
- Senior consulting: $150–300/hr general (quantum specialists above).

## Pricing models (all proposed; pick mix, Salik sets finals)
1. **Design-partner pilot (fixed fee)** — land first logos:
   Starter $15k (2–3 wks, 1 problem pack, 1 evidence pack) ·
   Standard $35–75k (4–8 wks, matches market) · Enterprise $100k+ (custom).
   Recommend anchoring first pilots at $25k, credited toward platform year.
2. **Platform subscription** — after M29 merge + control plane:
   Team $499/mo (workspaces, runs, desktop inspector) ·
   Enterprise $2.5–10k/mo (SSO/RBAC, audit export, billing, SLA).
   Priced per workspace, not per seat (simpler than lab-software per-seat).
3. **Usage credits (per verified run)** — mirror Edison precedent:
   $200/mo starter credit pack; Standard verified run $25;
   Quantum evidence run $250 (compute + resource estimation heavy).
4. **Services (productized)** — evidence pack production $7.5–25k/pack
   by molecule/system size; verification audit $15k+; workshops $5k/day.
5. **Freemium OSS** — Apache-2.0 core free forever; paid = hosted registry,
   hosted verify, control-plane deployment, support SLA.
Explicitly NOT: prize/win-contingent fees (conflict of interest; success =
accepted evidence pack, measured from envelopes).

## How money works (unit sketch)
- Compute marginal cost ≈ $0 at pilot scale (mlai cloud plan + dirgha-server
  already owned); services gross margin target ≥70% (templates + automation).
- Time-to-cash order: (1) services/pilots now, (2) grants in parallel
  (Unitary $4k, NEDO consortium), (3) subscriptions post-merge.
- Wedge economics: every free OSS run is a reference receipt that sells
  the next paid verification — distribution compounds, support cost stays low
  because verify is offline/deterministic (no per-customer infra).

## Risks to pricing
- Bottom-up willingness unproven until first paid pilot (priced by Salik).

## Appendix — price comp sources (fetched 2026-12-05)
- AI PoC $25–80k / pilots $30–80k: masterofcode.com/blog/ai-consulting-cost ·
  7linternational.com/blog/enterprise-ai-pilots-first-use-case-to-production ·
  ovidius.ai/enterprise/ai-proof-of-concept ($35–75k fixed)
- Eval/observability: arize.com/pricing (AX Pro $50/mo) ·
  usagepricing.com/blueprint/galileo-ai (from $100/mo per 1.2M spans) ·
  vendr.com/marketplace/arize (enterprise contract reports)
- Lab software per-user: cypherbio.ai/compare/benchling-alternatives
  (Signals Notebook $1,425/user/yr; Cypher Pro $50/user/mo) ·
  labarchives.com/pricing ($330–675/user/yr)
- Edison per-run precedent: endpoints.news (FutureHouse spinoff Edison $70M;
  $200/mo, 650 credits, ~200/run) — reported Dec 2025
- Edison/platform bundles could commoditize basic runs — moat is receipts +
  enterprise gates (RBAC/audit/budget), not run execution.
