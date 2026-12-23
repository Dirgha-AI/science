---
name: dataset-curation
description: Use when a dataset is about to be downloaded, cited or trained on — establish its licence, hash every file it ships, prove the splits do not leak subjects across train and test, and write a provenance record that survives a reviewer asking where the data came from and what may be done with it.
---

# Dataset curation

A dataset is admissible when three things are on record: where it came from,
what rights its licence grants, and what it is a hash of. Missing any one, the
result built on it inherits a claim nobody can check.

## When to use

- A paper or report cites a dataset and you need the licence before the first use.
- You are splitting data yourself and must prove no subject appears in two splits.
- A dataset was updated upstream and you need to know whether your copy changed.
- Someone hands you a file and says it is public — it probably is not.

## The record: `dataset-record.json`

One file per dataset, written next to the code that uses it:

```json
{
  "dataset_id": "fixture-clean-2026",
  "title": "Fixture measurements",
  "source_url": "https://example.org/datasets/fixture",
  "doi": "10.0000/fixture.dataset.1",
  "retrieved_at": "2026-12-23T00:00:00Z",
  "licence": {"spdx": "cc-by-4.0", "url": "https://creativecommons.org/licenses/by/4.0/"},
  "files": [{"path": "data.csv", "sha256": "<64 hex>", "bytes": 1024}],
  "splits": {"train": ["s01", "s02"], "test": ["s03"]},
  "derived_from": [],
  "record_sha256": "<sha256 of the canonical record without this field>"
}
```

`record_sha256` is what makes the record checkable: recompute it from the other
fields and a silent edit to a licence string shows up as a digest change.

## Workflow

1. **Find the licence, at the source, not at the mirror.** Record the SPDX
   identifier and the URL you read it at. If the page grants nothing, the
   licence is `unknown` and the dataset is not admissible.
2. **Classify the rights.** Redistribution is allowed for
   `cc0-1.0`, `cc-by-4.0`, `cc-by-sa-4.0`, `mit`, `apache-2.0`, `odc-by-1.0`.
   Research-only licences (`cc-by-nc-4.0`, `cc-by-nc-sa-4.0`, `odc-odbl-1.0`,
   `research-only`) are admissible for internal research but the record must say
   `redistribution: false`, and nothing derived is published as open data.
3. **Hash every file you actually hold**, not every file the archive lists:
   `sha256` plus byte count. A hash of a file you did not download proves nothing.
4. **Check the splits for subject leakage.** One subject id in two splits means
   a score measured on that data is optimistic; the record refuses the splits
   until they are disjoint.
5. **Write the record and its digest**, then re-run the check in CI or in the
   eval so a licence edit cannot land silently:

```bash
py tools/skill_evals.py --skill dataset-curation
```

6. **Keep the provenance chain.** `derived_from` names the upstream dataset ids
   and their `record_sha256` values, so a curated subset can be traced back
   through every transformation.

## Refusals

- No licence, or `unknown`: refuse the dataset. "Probably open" is not a licence.
- A licence off the allowlist: refuse and escalate — do not guess what
  "academic use only" permits.
- A file with no hash: refuse the record; an unhashed artefact cannot be shown
  to be the file you analysed.
- Splits that share a subject: refuse the splits, not the dataset — re-split by
  subject and record the new splits.
- Never publish a derived table from a research-only licence as open data.

## Eval

`py tools/skill_evals.py --skill dataset-curation` runs six cases offline: a
CC-BY dataset is admissible and redistributable, an unknown licence is refused,
a non-commercial licence is admissible but not redistributable, a file without a
hash is refused, splits that share a subject are refused with the subject named,
and the same record hashes to the same digest twice.
