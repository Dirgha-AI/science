# ADR 0004: One Decision Record for every consequential action

- **Status:** Proposed
- **Date:** 2026-12-15
- **Deciders:** trust plane / labs
- **Schema:** `packages/contracts/schema/decision-record.schema.json`
- **Related:** `dirgha_science/labs/receipts.py`, `dirgha_science/labs/receipt_bridge.py`,
  `dirgha_science/envelope.py`, `dirgha_science/labs/policy.py`,
  `dirgha_science/labs/schema/job-spec.schema.json`, `docs/SPEC.md`

## Context

Dirgha Science already signs things, but in three different dialects. `receipt_bridge.py`
enumerates them because a verifier has to tell them apart before it can trust anything:

1. **labs receipts** (`labs/receipts.py`): `{payload, signature, public_key, algorithm}`.
   Ed25519 over canonical JSON (sorted keys, compact separators) of the payload; the
   payload itself carries `payload_sha256` and `algorithm`. Used today for job
   attestations: `job_id`, `image_digest`, `provider`, `result_sha256`, `verdict`.
2. **core run-envelope receipts** (`envelope.py` + `signing.py`):
   `{task_id, manifest_sha256, head_hash, last_seq, scheme, signature, issued_at}`.
   The signature covers `head_hash` only. Schemes are `ed25519-v1`,
   `hmac-sha256-dev` and `unsigned-dev`; the trust anchor is supplied externally.
3. **ContextDesk receipts** (`labs/contextdesk/receipt.py`): labs-shaped outer
   object, but the payload binds `evidence_map_sha256` instead of `payload_sha256`.

Each dialect answers one narrow question ("did this job run on this image?", "is this
run log intact?", "is this dossier's evidence map bound?"), and none of them is a
general record of a consequential action *together with the policy decision that
authorised it*. Clinical approvals, spends and tool calls have no signed event at all;
sandbox jobs and lab measurements are scattered across `JobResult`, attestations and
evidence packs. An auditor has to know which artifact to look for and which verifier
to run.

Constraints that shape the answer:

- **No PHI in records.** The existing pattern is hashes plus data-class gating
  (`data_class` in the job-spec schema, placement policy in `policy.py`).
- **Offline verification.** `verify` never touches the network (AGENTS.md). Key
  material is either embedded or pinned by the caller.
- **Fail closed.** Unknown provider or data class denies (`policy.py`). A denial must
  carry a named reason, not just a boolean.
- **No silent trust changes.** AGENTS.md: receipt schemes are explicit; never
  silently upgrade or downgrade trust.

## Decision

Adopt **`DecisionRecord`** (JSON Schema 2020-12) as the one signed event format for
every consequential action. One record per action, for kinds `clinical_approval`,
`sandbox_job`, `lab_measurement`, `spend` and `tool_call` (closed enum; a new kind is
a schema version bump).

Required top-level members, all inside the signature:

| Field | Meaning |
|---|---|
| `kind` | Which consequential action this is. |
| `subject_hash` | SHA-256 of the salted subject identifier. |
| `actor {id, role, source}` | Who acted; `source` is `signed_manifest`, `human` or `service`. |
| `policy {decision, rule_id, reason_code}` | `allow` / `deny` / `escalate` plus the rule and machine-readable reason. |
| `inputs_sha256` | Hash of the canonical input manifest. |
| `output_sha256` | Hash of the canonical output (hash of the empty string when nothing ran). |
| `prev_hash`, `seq` | Position in the hash chain. |
| `timestamp` | RFC 3339 signing time. |
| `signature {alg, public_key, sig}` | Ed25519 over the record body. |
| `payload` | Open object for kind-specific detail. Hash-only. |

`additionalProperties: false` at the top level: no member can be added without a
schema version. `payload` is the only open surface, and it is hash-only: people and
records are referenced by salted SHA-256, never inlined.

**Signing.** Ed25519 over `canonical_json(record without "signature")`, the same
canonicalisation as labs receipts. `signature.public_key` is the raw 32-byte key,
base64-encoded. Verifiers MUST support pinning a trusted key instead of trusting the
embedded one (the labs verifier already does).

**Chaining.** `seq` starts at 0 and increments by one; `prev_hash` is the SHA-256 of
the canonical JSON of the previous record's signed body (signature member omitted),
with 64 zeros at genesis. This mirrors the run envelope's `prev_hash` / `hash`
convention (SPEC §2), so an auditor can walk the chain before checking signatures.

**Verdict: one format. Do not define a second "policy receipt" alongside an "action
receipt".**

## Why one format, not two receipts

The obvious alternative is two signed records per action: an approval/policy receipt
signed by the approver, and an execution receipt signed by the executor.

- **Pairing attacks.** Two independently signed receipts can be recombined. An
  `allow` from action A can be presented next to the output of action B unless both
  receipts bind the same subject, inputs and output. One record signs decision,
  inputs and output together, so they cannot diverge.
- **One verifier.** `receipt_bridge.py` already shows the cost of multiple dialects:
  format detection, ambiguity rules ("matches both shapes → unknown"), different
  trust anchors, different signed material. Two new formats would double that.
- **One chain.** Audit becomes: walk `seq`, check `prev_hash`, verify signatures,
  index by `kind` / `subject_hash`. Two formats means two chains and a join key that
  is itself unsigned.
- **Separation of duties survives.** A two-step approval is two DecisionRecords: a
  `clinical_approval` with `policy.decision = allow`, then the `sandbox_job` it
  authorises, each with its own actor and signature and linked by `subject_hash` /
  `prev_hash`. `escalate` is representable in `policy.decision`, with the resolution
  recorded as a follow-up record.
- **The policy decision stays independently readable.** It is a required signed
  field, not something buried in `payload`.

The cost accepted: every record carries policy even when the decision is trivially
`allow`, and payload discipline depends on review.

## Consequences

**Positive**

- One verifier and one audit format across clinical approval, sandbox jobs, lab
  measurements, spend and tool calls.
- Policy outcome, inputs and output are bound by a single signature and a single
  chain position.
- Hash-only structure keeps PHI out of the signed record while `subject_hash` still
  supports linkage by authorised parties.
- Offline verifiable with a pinned key; no network in `verify`.
- The closed top level means unknown fields fail closed and version changes are
  explicit.

**Negative / risks**

- `payload` is open by design, so semantic PHI leakage cannot be caught by the
  schema alone. Mitigations: per-kind key registry, review, hash-only writers.
- `kind` is a closed enum: every new action type is a schema change plus a pydantic
  mirror update in `labs/contracts.py`.
- An embedded `public_key` is convenient but easy to trust by mistake. Production
  verifiers must default to pinned anchors.
- Ed25519 only today; algorithm agility is unresolved (below).
- A chain is only as trustworthy as its genesis and head anchors. A self-contained
  record can be re-signed by anyone with their own key pair, so pinning and external
  anchoring remain necessary.
- `output_sha256` for deny/escalate is a convention (hash of the empty output), not
  a structural null. Writers must follow it.

## Migration from existing receipt formats

Do not break or re-sign history. Existing receipts stay valid under their own schemes
and verifiers; `receipt_bridge.verify_any` remains the compatibility layer.

1. **Schema (this change):** add `decision-record.schema.json`. Mirror it in
   `labs/contracts.py` only when the writer lands.
2. **Writer (next):** emit DecisionRecords for new actions only. Existing run
   directories are never rewritten.
3. **Adapters (after that):** when a legacy receipt must be represented in the chain,
   wrap it in a DecisionRecord whose payload records `legacy_format` and
   `legacy_receipt_sha256` (hash of the original receipt). The original receipt stays
   authoritative, and the wrapper must not claim more trust than the original. A
   wrapped `unsigned-dev` receipt records `legacy_scheme: "unsigned-dev"` and no
   stronger policy decision. Never a silent upgrade.
4. **Deprecation:** none yet. Revisit when every consequential action writes a
   DecisionRecord.

Mapping sketch:

- **labs receipt** → actor from the signing key, `output_sha256` from the result hash,
  `payload` from the attestation fields, `policy` from the placement decision.
- **core receipt** → `prev_hash` from `head_hash` at issuance,
  `payload.legacy_scheme` from the receipt scheme, `policy` from run verification.
- **ContextDesk receipt** → `payload.evidence_map_sha256`.

## Payload conventions (informative, not schema-enforced)

Initial expected keys per kind. Values are hashes or non-PHI operational data only.

| kind | payload keys |
|---|---|
| `clinical_approval` | `approval_id_hash`, `approver_id_hash`, `scope_hash`, `expires_at`, `consent_ref_hash` |
| `sandbox_job` | `job_id`, `provider`, `image_digest`, `exit_code`, `stdout_sha256`, `attestation` |
| `lab_measurement` | `instrument_id`, `assay_code`, `measurement_sha256`, `qc_status` |
| `spend` | `amount_minor`, `currency`, `vendor_id`, `invoice_sha256` |
| `tool_call` | `tool_name`, `tool_version_sha256`, `args_sha256`, `result_sha256` |

None of these may carry a name, MRN, date of birth, address, free text or a raw
clinical value.

## Open questions

1. **`output_sha256` when nothing ran:** nullable vs hash-of-empty. Current choice:
   hash of the empty string; revisit if deny records dominate.
2. **Key management:** how are rotation and revocation represented (`actor.id` as key
   id? a payload key history?), and do production verifiers always require a pinned
   key?
3. **Chain scope and anchoring:** per-tenant, per-subject or one global chain? How is
   genesis published and how are heads anchored externally (TSA, transparency log,
   git tag)?
4. **Timestamp trust:** the actor signs its own clock. Do we need an attestation or
   TSA for regulatory-grade time?
5. **Algorithm agility:** how do we add ES256 or post-quantum ML-DSA without breaking
   the `alg` enum (per-algorithm signature sub-schemas?).
6. **Payload governance:** who registers a new kind's payload keys, and do we ever add
   per-kind `if/then` schemas or keep payload open?
7. **Subject salt management:** salted hashes need a salt policy; one global salt
   makes cross-record linkage trivial.
8. **Retention and deletion:** records are pseudonymous, not anonymous. How do
   deletion requests interact with an append-only chain (tombstone records, payload
   minimisation)?
9. **Escalation lifecycle:** is `escalate` terminal, or must it be followed by a
   resolution record with the same subject and inputs?
10. **Where `packages/contracts/` lives:** `labs/contracts.py` names it as the schema
    source of truth, but it is not present in the `dirgha-science-work` checkout.
    Confirm the monorepo location before the writer imports it.

## References

- `dirgha_science/labs/receipts.py` — Ed25519 receipt over canonical JSON, hash binding.
- `dirgha_science/labs/receipt_bridge.py` — the three existing dialects and their verifiers.
- `dirgha_science/envelope.py` — hash-chained run log and core receipts.
- `dirgha_science/labs/policy.py` — fail-closed placement decisions and reason codes.
- `dirgha_science/labs/schema/job-spec.schema.json` / `job-result.schema.json` — sibling contracts.
- `docs/SPEC.md` §2–3 — envelope and offline verification.
- `AGENTS.md` rules 2–4 — verify before claiming success, no secrets, conformance first.
