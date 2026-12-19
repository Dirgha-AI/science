# Workflow and reproducibility metadata interop (SC4)

`dirgha_science.workflow_interop` imports and exports deterministic metadata
envelopes for four external workflow/reproducibility metadata formats:

| Selector | Native artifact(s) | Notes |
|---|---|---|
| dataflow config | `nextflow.config` | Parses standard `manifest`/`params`/`process` blocks; exporter also writes a canonical `// dirgha-metadata:` comment for exact round-trips. |
| rule file | `Snakefile` | Reads the canonical `# dirgha-metadata:` envelope comment; exporter emits `rule all` plus per-step rules with a pinned container directive. |
| pipeline lock pair | `dvc.yaml` + `dvc.lock` | Reads the canonical `# dirgha-metadata:` comment in the pipeline file; exporter writes deterministic stage deps/outs with SHA-256 pins to the lock file. |
| experiment run JSON | `run.json` | Reads/writes `info`/`data.params`/`data.tags`/`inputs.dataset_inputs`/`outputs.model_outputs`; tags carry git, container, environment, inputs/outputs, label, and optional re-execution record. |

## Envelope schema

`schema` is `dirgha.science.workflow-metadata.v1`. Each envelope pins:

- `workflow`: name, version, steps
- `git.commit`
- `container.image` and `container.digest` (`sha256:<64 hex>`)
- `environment`: Python version, Node version, lockfile path + SHA-256, and a
  deterministic `fingerprint = sha256(canonical_json({python_version, node_version, lockfile}))`
- `inputs` and `outputs`: sorted relative paths with SHA-256 hashes
- `parameters`: arbitrary JSON object
- `label` and `reexecution`

Serialization is canonical (`json.dumps(..., sort_keys=True)`), so export is
byte-deterministic for a given envelope.

## Labels: recorded vs re-executed vs reproduced

- **`recorded`** (default on import/export): metadata recorded from an external
  tool. No claim of re-execution.
- **`re-executed`**: a run happened, but pinned fields did not all match.
- **`reproduced`**: only assignable through `record_reexecution(recorded,
  observed, recheck_digests=..., root=...)`, which requires every pinned field
  to match (git commit, container digest, environment fingerprint, input and
  output hashes) and records the executed/matched checks. Forging `reproduced`
  without a complete re-execution record raises `LabelHonestyError` on
  validation, import, and export.

`label_for_reexecution(executed=False, matched=False)` returns `recorded`;
`executed=True, matched=False` returns `re-executed`; `executed=True,
matched=True` returns `reproduced`. `executed=False, matched=True` is rejected.

## Mismatch detection and digest re-check

`compare_reproduction(recorded, observed)` fails closed with named errors:

| Field differs | Error |
|---|---|
| git commit | `GitCommitMismatchError` |
| container digest | `ContainerDigestMismatchError` |
| environment fingerprint | `EnvironmentFingerprintMismatchError` |
| input hash map | `InputHashMismatchError` |
| output hash map | `OutputHashMismatchError` |
| on-disk artifact re-hash | `DigestRecheckError` |

Pass `recheck_digests=True, root=<dir>` to `compare_reproduction` or
`record_reexecution` to recompute SHA-256 for every referenced input/output file
under `root`; missing or changed files raise `DigestRecheckError`. The re-check
is optional; without it only metadata hashes are compared.

## CLI

```bash
dirgha-science workflow import <format> <native-file> --out envelope.json
dirgha-science workflow export envelope.json <format> <native-file>
dirgha-science workflow compare recorded.json observed.json [--recheck-digests --root DIR]
dirgha-science workflow recheck envelope.json DIR
```

`compare` and `recheck` exit non-zero and print `{"ok": false, "error":
"<NamedError>", ...}` on mismatch.

## Honest limits

- Importing metadata is a record of an external claim, not proof of execution.
  `reproduced` requires an observed envelope from a real re-execution.
- The adapters do not execute workflows, fetch containers, or contact external
  services. No network access is used.
- Native metadata without a pinned metadata comment/record fails closed where
  required git/container/environment fields cannot be recovered.
