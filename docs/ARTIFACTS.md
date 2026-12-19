# Content-addressed artifacts and provenance export

`dirgha_science.artifacts` pins research outputs by SHA-256 and byte size,
verifies them offline from disk, and exports deterministic provenance bundles
as RO-Crate and PROV JSON-LD. The module is standard-library only and performs
no network I/O.

## Store layout

```text
<store>/
  manifest.json            # pinned entries: id, path, sha256, size, media_type, storage
  evidence/a.json          # payload when storage == "file"
  tables/b.csv
<cas>/                     # optional content-addressed directory
  sha256/<digest>          # payload when storage == "cas"; identical bytes stored once
```

Each manifest entry is unique by `id` and by normalized relative `path`.
`manifest.json` is written with sorted keys and sorted entries, so the same
artifact set always produces the same manifest bytes. The manifest pin
(`manifest_sha256`) is the SHA-256 of the canonical JSON form of the manifest.

### Library

```python
from dirgha_science.artifacts import ArtifactStore, verify_store, export_rocrate

store = ArtifactStore("store")                       # file mode
store.add_bytes("evidence/a.json", b'{"a": 1}\n', media_type="application/json")
store.add_file("tables/b.csv", "local/b.csv")

# Optional CAS directory: blobs live under <cas>/sha256/<digest> and dedupe.
cas_store = ArtifactStore("store2", cas_dir="cas")
cas_store.add_bytes("data/one.txt", b"same bytes\n")
cas_store.add_bytes("data/two.txt", b"same bytes\n")  # one blob, two pins

report = verify_store("store", expected_manifest_sha256=store.manifest_sha256())
assert report.ok, report.errors
```

### CLI

```bash
python -m dirgha_science.cli artifacts add store evidence/a.json local/a.json
python -m dirgha_science.cli artifacts add store data/one.txt local/one.txt --cas cas
python -m dirgha_science.cli artifacts verify store --manifest-sha256 <pin>
python -m dirgha_science.cli artifacts verify store --cas cas
python -m dirgha_science.cli artifacts export store crate --name "Run bundle"
python -m dirgha_science.cli artifacts prov store provenance.jsonld
python -m dirgha_science.cli artifacts verify-crate crate --bundle-sha256 <bundle-hash>
```

`verify` exits nonzero on any failure. `export` and `prov` verify the store
before writing anything and refuse a non-empty export directory.

## Fail-closed verification

`verify_store` re-reads and re-hashes every pinned payload and reports all
problems found:

- missing payload file (`missing artifact`)
- byte size mismatch (`size mismatch`), including truncation
- digest mismatch (`sha256 mismatch`), including swapped payloads
- duplicate manifest `path` or `id` entries
- malformed schema, invalid digest/size types, unsafe paths (`..`, absolute)
- optional manifest pin mismatch (`expected_manifest_sha256`)
- existing CAS blob with corrupt content is rejected when adding new content

Verification checks integrity and pin consistency, not that the producer was
honest about what the bytes mean.

## Deterministic exports

`export_rocrate(store, out_dir, ...)` produces:

```text
out_dir/
  ro-crate-metadata.json   # @context, @graph: descriptor, Dataset, CreateAction, SoftwareApplication, File entities
  manifest.json            # normalized artifact manifest
  data/<artifact path>     # materialized payload files (also from CAS)
  provenance.jsonld        # PROV JSON-LD graph (disable with include_prov=False)
```

Every `File` entity carries `contentSize`, `encodingFormat`, and `sha256`
matching the bytes on disk. `hasPart` lists all payload files in sorted order.
Exports omit timestamps unless `created` is explicitly passed, so repeated
exports of the same store are byte-identical. `bundle_hash(out_dir)` hashes the
sorted relative paths, sizes, and content digests of the tree; the same store
exports to the same bundle hash regardless of insertion order or target path.

`export_prov_jsonld(store, out_file, ...)` writes a deterministic PROV JSON-LD
graph with one `prov:Entity` per unique content digest, an export
`prov:Activity`, a `prov:SoftwareAgent`, and a bundle entity referencing the
manifest pin.

`validate_rocrate(crate_dir)` is an offline structural validator: it checks
`@context`, the metadata descriptor (`CreativeWork`, `about: ./`,
`conformsTo`), the root `Dataset`, `hasPart` uniqueness, presence and type of
every listed `File` entity, re-hashed `sha256` and `contentSize`, unlisted
files, and symlinks. It validates structure and byte pins; it does not execute
code or contact the network.

## Scope notes

- This slice does not implement garbage collection/pruning of unreferenced CAS
  blobs, `.eln` packaging, remote storage, external timestamp/log anchoring, or
  workflow DAG execution.
- Existing run envelopes are not rewritten automatically; callers add run
  evidence files to a store explicitly.
