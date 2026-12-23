# arXiv bundle: figures hashed, claims cited to the runs behind them

A finished run leaves the lab as a paper, and a paper is where a reader stops
being able to check anything. `dirgha-science bundle` closes that gap: it builds
the directory an arXiv submission is (LaTeX sources, figures, `CITATION.cff`, a
metadata stub) together with `manifest.json`, which hashes every figure and binds
every cited claim to the run id whose envelope produced it.

```text
dirgha-science bundle build <spec.json> --out dist/paper
dirgha-science bundle verify dist/paper [--runs-root runs]
```

Exit codes: `0` built or verified, `1` bad input, `4` refused — the build wrote
nothing and the reason is in the JSON output under `refusals` (verify: `errors`).

## The spec

The spec sits in the manuscript directory, and `paper.main` and every figure path
are relative to it. Nothing in the spec is implied; the defaults are the honest
ones.

```json
{
  "schema": "dirgha.arxiv-bundle-spec/v1",
  "title": "Sealed evaluators on a demo task",
  "version": "0.1.0",
  "authors": [{ "name": "Salik Shah", "affiliation": "Dirgha" }],
  "abstract": "One sealed evaluation, its convergence sweep, and the run behind both.",
  "arxiv": { "primary_category": "cs.SE", "categories": ["cs.SE"] },
  "paper": { "main": "main.tex" },
  "runs_root": "../../runs",
  "figures": [
    { "path": "figures/fig1.pdf", "caption": "Residual against sweep index.", "run_id": "20261223T101500-a1b2c3" }
  ],
  "claims": [
    { "claim_id": "c1", "text": "The sealed evaluator scored 0.91.", "run_id": "20261223T101500-a1b2c3",
      "locator": "sec:results" }
  ]
}
```

`runs_root` (or `--runs-root`) is where the run envelopes live: for each cited run
id the builder finds `<runs_root>/<run_id>/manifest.json` + `receipt.json`, or a
directory of that name anywhere under the root.

## Claim markers in the manuscript

A claim is only "cited" if the manuscript marks it. Two markers are recognised:

```latex
The sealed evaluator scored 0.91 on the demo task\claimref{c1}.   % for people/PDFs
% claim: c2                                                       % for a TODO whose number is not written yet
```

`\claimref{id}` is defined by `dirgha-claims.sty`, which the builder writes into
the bundle (LaTeX2e only, no package dependencies), so
`\usepackage{dirgha-claims}` keeps the paper compiling. The builder also writes `evidence.tex` — a claim → run id →
envelope digest table — which the manuscript pulls in with `\input{evidence}`.

Markers are matched in both directions: a spec claim the manuscript never marks
is refused, and a marker with no claim behind it is refused.

## The manifest

`manifest.json` (`dirgha.arxiv-bundle/v1`) is the bundle's evidence record:

| Field | Meaning |
|---|---|
| `paper.sources[]` | every copied source file with `sha256`, `bytes`, and `generated` for the two files the builder writes |
| `paper.sources_sha256` | one digest over the sorted `(path, sha256)` list |
| `figures[]` | `path`, `sha256`, `bytes`, `caption`, `run_ids` |
| `runs[]` | per run: `run_id`, `task_id`, `envelope_manifest_sha256`, `receipt_head_hash`, `receipt_scheme`, `trust`, `seal`, `evidence` |
| `claims[]` | per claim: `claim_id`, `text`, `run_id`, `figure`, `locator`, and the run's `run_manifest_sha256` / `run_receipt_head_hash` copied next to it |
| `sidecars[]` | `CITATION.cff`, `arxiv-metadata.json`, `README-bundle.md` with digests |
| `verification` | counts, and `runs_unsigned` naming every run whose envelope carries no signature |
| `body_sha256` | sha256 of the canonical JSON of the manifest without this field |

`body_sha256` is what makes tampering visible: editing a claim's run digest in
`manifest.json` no longer matches its own body hash.

The trace a reader follows: a number in the text → its marker → `claims[]` →
`run_id` → `runs[]` → `envelope_manifest_sha256` → the run's `receipt.json`,
which re-hashes offline with `dirgha-science verify <run>`.

## Refusal codes

Every refusal is `code: detail`, and every one of them stops the build.

| Code | When |
|---|---|
| `claim-without-run-id` | a claim has no `run_id` (or a blank one), so its number cannot be traced |
| `figure-not-in-manifest` | the manuscript `\includegraphics` a path that `figures[]` never declares |
| `figure-missing` | `figures[]` declares a file that is not on disk |
| `run-not-found` | a cited run id has no envelope under `runs_root` |
| `run-unverified` | the envelope exists but does not re-hash (edited event chain, receipt mismatch) |
| `claim-not-cited-in-manuscript` | a spec claim the manuscript never marks |
| `claim-ref-undefined` | a `\claimref` / `% claim:` marker with no claim in the spec |
| `manuscript-missing` | `paper.main` is not there |
| `output-exists` | `--out` exists and `--overwrite` was not passed |
| `spec-invalid` | the spec is malformed, a path escapes the manuscript root, or an id is duplicated |

`verify` reports a different set on a built bundle: `figure-hash-mismatch`,
`source-hash-mismatch`, `sidecar-hash-mismatch`, `manifest-hash-mismatch`,
`claim-run-missing`, plus the build codes it can re-check
(`claim-without-run-id`, `claim-not-cited-in-manuscript`, `figure-missing`,
`run-unverified`).

## What this proves, and what it does not

- It proves the figures and sources in the bundle are byte-for-byte the ones that
  were hashed, and that every claim names a run whose envelope re-hashes offline.
- When a run's envelope is `unsigned-dev`, the bundle still verifies its chain but
  records it in `verification.runs_unsigned` — integrity-checked, not
  authenticated. Signing the envelope and passing a trust store is the stronger
  path and does not change the bundle.
- It does not compile the LaTeX. Compile is the author's gate (`pdflatex` on the
  bundle root); the builder only guarantees that the source it ships is the source
  it hashed.
- It does not re-check whether a run's number is physically right, only that the
  run exists, verifies, and is the one the claim names. Convergence refusal
  (`unconverged-sweep`) happens upstream in the evaluator, and a run that was
  refused carries no score to cite.
