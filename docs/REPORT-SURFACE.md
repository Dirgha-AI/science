# Report and notebook surface (SC6 slice)

`dirgha_science.labs.report_surface` turns claims plus hash-pinned evidence
(artifacts/receipts) into a verifier-gated report, deterministic Markdown and
HTML exports, and a minimal nbformat-4 notebook record.

## Inputs

- **Claims**: objects with `claim_id`, `text`, and `evidence_refs` (evidence ids
  or `{evidence_id, sha256}` refs). A claim is unresolved when `resolved` is
  `false`, `status` is `unresolved`/`open`/`pending`, or it cites no evidence.
- **Evidence**: objects (or an id -> object mapping) with `evidence_id`, `kind`
  (`artifact`, `receipt`, ...), and a 64-character lowercase `sha256`. Optional
  `locator`, `content` or `path` (with `content_root`) are re-hashed; optional
  `contradicts_claims` / `supports_claims` link evidence back to claims.

## Gate

`build_report(...)` runs `audit_citations(...)` before anything renders. Any
issue raises `ReportBlocked` with named reason codes in `.reasons`:

- `unresolved_claim`, `dangling_evidence_ref`, `invalid_evidence_hash`
- `evidence_hash_mismatch`, `evidence_content_missing`
- `conflicting_evidence` (same id, conflicting hash/kind/locator)
- `claim_evidence_conflict` (contradiction or claim ref hash mismatch)
- `dangling_claim_ref`, `duplicate_claim_id`, `empty_claim_text`

A blocked report never produces export files.

## Deterministic export

`render_report_markdown` and `render_report_html` sort claims and evidence by
id, escape user text, and emit no timestamps or randomness. `export_report`
writes `report.md`, `report.html` and `notebook.ipynb`; repeated calls are
byte-identical.

## Reviewer independence

`approve_report(report, reviewer=...)` rejects `reviewer == report.author` (or a
blank reviewer) with `SelfApprovalError` (a subclass of the existing
`IndependenceError`). Approval records always carry `approval_sha256`; passing
an Ed25519 private key adds a signed receipt (`labs.receipts`). `verify_approval`
checks the hash binding, independence, and optional signature. `export_report`
and `notebook_record` reject approvals that do not bind the report hash.

## Notebook record

`notebook_record(report, approval=None)` returns a minimal nbformat-4 JSON
document whose `metadata.dirgha_science` links `run_id`, `report_sha256`,
claims with expanded evidence hashes, the evidence list, and optional approval.
`save_notebook` / `load_notebook` round-trip the record deterministically.

## Verification

```bash
python3 -m pytest tests/labs/test_report_surface.py -q
```
