# External review pack, anchoring, and docs truth pass

This document describes the offline release and external-review surface for
Dirgha Science. Everything here runs without network access.

## Anchoring

`dirgha_science.anchor` provides a pluggable anchor interface with three
provider shapes over offline fixture proofs:

| Provider id | Proof shape | Verification key |
|---|---|---|
| `ots-style-v1` | Hash commitment over canonical bundle hash + nonce | none (recompute commitment) |
| `transparency-log-style-v1` | Merkle inclusion proof in a fixture log (tree size bound into root) | none (recompute leaf/root) |
| `rfc3161-style-v1` | Signed timestamp token body (`tst_info`) | Ed25519 public key |

Every anchor document binds a canonical bundle hash. Verification recomputes
the hash from the bundle (or checks an expected hash) and fails closed on
absence, malformed fields, unknown providers, missing keys, or any mismatch.

```bash
dirgha-science anchor create bundle.json --provider ots-style-v1 --out anchor.json
dirgha-science anchor verify anchor.json bundle.json
dirgha-science anchor create bundle.json --provider rfc3161-style-v1 \
  --key-file priv.pem --out anchor.json
dirgha-science anchor verify anchor.json bundle.json --pub-key-file pub.pem
```

## Release pack

`dirgha_science.release` builds a deterministic release directory containing:

- `sbom.cdx.json`: minimal CycloneDX-shaped SBOM derived from `pyproject.toml`
  metadata and runtime dependencies (no network lookup).
- `licence-scan.json`: offline licence scan of project metadata, declared
  dependency licences, and repository licence files; denied licences fail the
  verdict.
- `release-manifest.json`: deterministic artifact list with SHA-256 and byte
  sizes.
- `release-manifest.sig.json`: Ed25519 signature over the manifest bytes
  (`ed25519-v1` scheme).
- `anchor.json` (optional): anchor proof binding the manifest.
- `external-review/CHECKLIST.md`: reviewer independence, integrity, anchoring,
  evidence, truth-pass, and decision checklist.
- `external-review/EVIDENCE-INDEX.json`: evidence file hashes and runnable
  verification commands.

```bash
dirgha-science release build --repo-root . --out dist/release \
  --key-file priv.pem --anchor-provider ots-style-v1
dirgha-science release verify dist/release --pub-key-file pub.pem --require-anchor
```

Verification fails closed on a missing or tampered signature, manifest byte
change, artifact hash mismatch, invalid SBOM, failing licence verdict, or
invalid anchor proof. No clinical, medical-device, or GxP compliance claims
are made in any generated artifact.

## Docs truth pass

`dirgha_science.truthpass` (and `tools/docs_truth_pass.py`) flags stale
version/CLI labels, blocked-status claims, and affirmative medical/GxP claims
for review. Negated scope statements such as "not a medical device" are not
flagged.

```bash
python tools/docs_truth_pass.py --root .
python tools/docs_truth_pass.py --root . --json --fail-on-findings
dirgha-science truth-pass --root . --fail-on-findings
```

The script exits 0 by default (review aid); `--fail-on-findings` makes any
finding fatal for a release gate.

## Verification

```bash
python -m pytest tests/test_sc8_anchor_release.py -q
```

The targeted suite covers anchor tamper and absence fail-closed behavior,
SBOM shape and determinism, licence scan blocking, signed manifest verification
and tamper failure, deterministic release builds, truth-pass detection of
planted stale/blocked/claim text, and absence of medical/GxP claims in
generated outputs.
