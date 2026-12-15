# Demo: the hero evidence run

This folder holds the supporting material for the measured hero run behind
the Science README numbers. One recorded run, kept small on purpose: the
output map lives here, the run metadata and verifier report live in
[`../evidence/`](../evidence/), and the runnable checks live in the Labs
code and conformance examples. Nothing here needs a key to inspect.

## Try it now (no key, no network)

Offline replay of the committed example through the same schema and
citation checks the live pipeline uses:

```bash
python3 -m dirgha_science.labs.contextdesk replay
```

Expected: `PASS demo-offline`, with 4 explanations, 8 evidence items, and
2 cross-document conflicts across 16 synthetic corpus records.

Conformance for the medical evidence task (baseline passes, broken
control fails):

```bash
dirgha-science conformance examples/medical-evidence
```

Expected: baseline score 1.0, broken score 0.0.

## The recorded run

One request. A medical literature corpus (PCOS) went to SubQ Savant in a
single request. No chunking. No retrieval stage. Savant returned a cited
evidence map. A deterministic verifier then re-checked every quote against
the corpus: keep it, correct it, or drop it.

| Artifact | What it proves |
|---|---|
| [`hero-run/pcos-evidence-map.json`](hero-run/pcos-evidence-map.json) | The recorded output: case summary, explanations, evidence items, conflicts |
| [`../evidence/opencode-ses_d8a87d6c3ffeKWEDPgvnGh8kQg.json`](../evidence/opencode-ses_d8a87d6c3ffeKWEDPgvnGh8kQg.json) | Run metadata: 1,521,736 input tokens in the first request, $0 through OpenCode |
| [`../evidence/opencode-ses_d8a87d6c3ffeKWEDPgvnGh8kQg.verify.json`](../evidence/opencode-ses_d8a87d6c3ffeKWEDPgvnGh8kQg.verify.json) | Verifier report: 10 kept, 2 corrected, 1 dropped, 0 unresolved |
| [`../evidence/eval-report.md`](../evidence/eval-report.md) | Frozen evaluation: citation validity and quote fidelity measured at 1.0 |

The corpus in that request reached the model's verified ceiling: 7,055 of
11,166 records attached. Single request, but not the entire corpus, and
the difference matters. Quotes in the map are short excerpts from
licence-filtered CC0 and CC-BY papers.

## Honest limits

Say them here, before anyone has to dig for them:

- The corpus itself is not committed, by licence design. Regenerate it
  with the Labs fetch pipeline (`fetch-corpus`). Because the corpus is
  absent, the recorded map cannot be re-verified against it from this
  repo alone. The offline replay above uses the committed synthetic
  fixture instead, and that is the check anyone can run today.
- The recorded run used the free OpenCode transport through the
  predecessor harness, which is how the $0 figure was measured. A live
  rerun from this repo's CLI (`contextdesk run`) needs your own
  `SUBQ_API_KEY` and `SUBQ_BASE_URL`.
- Simulation only. The dossier is a fictional composite. This is not a
  medical device and makes no diagnosis.

## Folder map

- `demo/` — supporting material for judging and reproduction (this folder)
- `hero-run/` — the recorded output map from the measured run
- `../evidence/` — run metadata, verifier report, frozen evaluation
- `../examples/medical-evidence/` — conformance task, baseline 1.0, broken 0.0

GitHub Actions workflows live in `.github/workflows/`, as usual. Demo
records belong here, where a reviewer looks for them first.
