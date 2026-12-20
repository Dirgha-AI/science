# ELN / RO-Crate / `.eln` Interop

Dirgha Science can export a run envelope plus its evidence as a portable
`.eln` archive, validate RO-Crate metadata locally, and import `.eln` fixtures
back into a run directory with structured run/evidence records. Everything is
offline and stdlib-only.

## Archive layout

An exported `.eln` is a deterministic zip (stored entries, fixed timestamps,
sorted paths):

```
ro-crate-metadata.json    RO-Crate JSON-LD: @context + @graph
payload/manifest.json     run manifest
payload/events.jsonl      hash-chained events
payload/receipt.json      signed/unsigned receipt
payload/evidence/...      evidence files
payload/paper/...         paper artifacts
payload/attempts/...      attempt artifacts
anchor-proof.json         optional offline anchor proof
```

`ro-crate-metadata.json` follows RO-Crate 1.1 shape: a root `Dataset` entity
with `@id: "./"`, a `CreativeWork` metadata descriptor (`@id:
"ro-crate-metadata.json"`, `about: {"@id": "./"}`), and one `File` entity per
payload/anchor file carrying `sha256`, `contentSize` and `encodingFormat`. The
root entity lists all files in `hasPart` and records `bundle_sha256`,
`receipt_head` and `receipt_scheme` in `additionalProperty`.

The bundle hash is a content-addressed sha256 over sorted payload entries
(`path`, `sha256`, `bytes`). Because metadata and zip headers are deterministic,
export -> import -> export produces byte-identical archives and the same bundle
hash.

## Commands

```bash
dirgha-science export-eln <run_dir> --out run.eln [--anchor rfc3161|ots]
dirgha-science validate-eln run.eln [--require-anchor]
dirgha-science import-eln run.eln --out <dest_run_dir> [--require-anchor]
dirgha-science verify-anchor proof.json --bundle-sha256 <hex>
```

Library entry points live in `dirgha_science.eln`: `export_eln`,
`import_eln`, `validate_eln`, `validate_rocrate`, `bundle_hash`.

## Validation and import guarantees

`validate_eln` checks zip path safety (no absolute paths, traversal, duplicate
entries, encryption or oversized archives), RO-Crate structure, that every
archive file is described with matching sha256/contentSize, that required
envelope files are present, that the declared bundle hash matches the payload,
and that any anchor proof binds that bundle hash. `import_eln` runs the same
validation before writing anything, then verifies the envelope hash chain with
`verify_run` (fail-closed by default; `--allow-invalid-chain` is explicit).
Imported runs return `run`, `events`, `evidence`, `bundle_sha256` and any
`anchor_proof` records.

## Anchor hook (offline fixtures)

`dirgha_science.anchor` defines an `AnchorProvider` protocol (`create(bundle_sha256)`
and `verify(proof, expected_bundle_sha256)`) with two deterministic offline
fixture shapes:

- `rfc3161-fixture`: timestamp-token-shaped proof with a message imprint over
  the bundle digest, TSA label, generation time, serial and policy.
- `ots-fixture`: operations-chain proof (`sha256` / `append` / `prepend`) that
  derives a Merkle root from the bundle digest.

Every proof carries `proof_sha256` over its canonical body and supports optional
HMAC-SHA256 signing via `hmac_key`. Verification fails closed on absence,
malformed fields, bundle-hash mismatch, tampered body/ops, or a missing/wrong
HMAC key. These fixtures are structural offline proofs for tests and dry runs;
they are **not** cryptographic timestamp-authority or calendar-attestation
signatures. A real external provider can implement the same `AnchorProvider`
interface and plug into `export_eln(..., anchor_provider=...)` without changing
the archive format.

## Fixtures and tests

`tests/fixtures/eln/` contains an importable `sample-run.eln` plus
`anchor-rfc3161-fixture.json` and `anchor-ots-fixture.json` bound to its bundle
hash. Run the targeted suite with:

```bash
python3 -m pytest tests/test_eln.py -q
```
