# Dirgha Science — pilot SOW template (M4 prep, draft)

Status: DRAFT. No pilot priced or promised. Amounts: TO BE SET BY SALIK.

## Scope (bounded)
- One customer problem pack converted to a sealed science-kit task
  (task.md + sealed evaluate.py + spec.json with budgets).
- Investigation loop runs in customer-approved sandbox (mlai cloud or
  customer runner); every attempt recorded in a signed envelope.
- Deliverables: run envelopes (verify offline), evidence pack(s),
  ablations + posthoc summaries, paper stub with receipt head.
- Gate: `require_evidence=true` — runs without an evidence pack or
  ablations produce BLOCKED papers, never clean claims.

## Metrics (measured from envelopes, not asserted)
- Reproducibility: independent `verify` pass rate on delivered runs.
- Budget adherence: recorded tokens/usd/wallclock vs spec caps.
- Evidence completeness: % claims with evidence_refs resolved.
- Evaluator integrity: conformance (baseline/broken) green before runs.

## Exclusions
- No wet-lab/hardware execution in pilot scope (simulation only).
- No publication/submission on customer's behalf without written approval.
- No GitHub push/PR by the kit; results handed back as artifacts.

## Commercial shape (for Salik to price)
- Design-partner pilot: fixed scope above, success = receipts verify +
  one evidence pack accepted by customer's domain reviewer.
- Follow-on: control-plane deployment (RBAC/audit/billing) via Dirgha
  pilot machinery; per-run credits optional.
