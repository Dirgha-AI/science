---
name: figure-integrity
description: Use when a figure, table or headline number is about to be published — check every numeric claim against the evidence map record it names, catch values that drifted from the run, and refuse a panel that cites a record which is retracted or missing.
---

# Figure integrity

A figure is a claim with a picture attached. Every number in a caption, axis,
abstract or panel is either carried by a record or it is decoration. This check
makes that distinction mechanical, before a reader makes it for you.

## When to use

- A figure is frozen for a paper, a deck, a report or a preprint.
- A number in the abstract needs to match the number in the results section.
- A figure was regenerated from a new run and the caption was not.
- Before any external release of a plot or table.

## The figure record: `figure-record.json`

```json
{
  "figure_id": "fig2",
  "panels": [
    {
      "id": "2a",
      "caption": "Recovery under the fixture protocol.",
      "claims": [
        {"text": "recovery reached 12.5%", "record_id": "c1", "value": 12.5, "unit": "%"}
      ]
    }
  ]
}
```

Each claim names one `record_id` in the run's `evidence-map.json` and restates
the value and unit it shows. The check compares restated values against the
map, so a caption edited after the run is caught rather than shipped.

## Workflow

1. **Load the verified evidence map** and the retraction record together:

```bash
python -m dirgha_science.cli verify runs/<name> --key-file key.bin
python -c "import json; d=json.load(open('runs/<name>/run.json')); print(json.dumps(d['excluded_sources'], indent=2))"
```

2. **Extract every numeric claim** from the figure: caption, axis labels, tick
   values in the text, abstract sentences that refer to the panel. A claim you
   cannot tie to one record is a finding, not a rounding problem.
3. **Record each claim with its `record_id`, value and unit**, then run:

```bash
py tools/skill_evals.py --skill figure-integrity
```

4. **Resolve every finding** by fixing the figure, re-recording the claim
   against a new run, or removing the sentence. Never by widening a tolerance.
5. **Re-run against a fresh verification** after any regeneration, and keep the
   `verify-report.json` from the same run the figure was drawn from.

## Finding kinds

| Kind | Meaning |
|---|---|
| `value-mismatch` | the figure states a number the record does not carry |
| `unit-mismatch` | the number is right, the percentage/absolute label is not |
| `unrecorded-claim` | a claim with no `record_id` behind it |
| `unknown-record` | a `record_id` the evidence map does not contain |
| `retracted-citation` | a claim resting on a retracted or excluded source |

## Refusals

- Do not loosen the tolerance to make a figure pass; a drift is a drift.
- Do not cite a retracted record, in a caption or a footnote — the ingest
  already excluded it and the run records why.
- Do not average, smooth or re-derive a number in the caption; a derived number
  needs its own record.
- Do not publish a panel whose every claim is `unrecorded-claim` because "the
  methods explain it".

## Eval

`py tools/skill_evals.py --skill figure-integrity` runs six cases offline: a
figure whose claims match the map produces no findings, a drifted value is
flagged, a unit label swap is flagged, a claim with no record is flagged, a
record id absent from the map is flagged, and a claim resting on a retracted
record is flagged as `retracted-citation`.
