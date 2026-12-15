# Sancho Context Desk eval report

Generated: 2026-12-14T17:01:35.965723+00:00

Thresholds are **hypotheses** frozen before the first full run; they are not measured results.

| Metric | Name | Value | Threshold | Threshold status | Result |
| :--- | :--- | ---: | ---: | :--- | :--- |
| M1 | citation_id_validity | 1.000 | 0.980 | hypothesis | pass |
| M2 | quote_span_fidelity | 1.000 | 0.900 | hypothesis | pass |
| M6 | prompt_tokens | 1,521,736 | 3,400,000 | hypothesis | pass |
| M7 | rag_baseline_recall | 0.000 | not run | measured | reported |

## Notes

- M1/M2 are computed on the supplied evidence map; they are not a model run.
- M6 is measured from the supplied run metadata when present; otherwise unrun.
- M7 is a BM25 retrieval-only baseline over the supplied corpus, not a model call; planted-cluster recall is only meaningful when checkpoints match the corpus.
- M3/M4/M5/M8 are not computed by this offline harness.
- Thresholds are pre-registered hypotheses, not measured results.
