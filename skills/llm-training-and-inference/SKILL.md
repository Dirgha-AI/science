---
name: llm-training-and-inference
description: Use the pretrain-index v0.5.0 corpus (354 technique specs, 39 recipes, 24 lab dossiers, 1,104 verified sources) to answer LLM pre-training, fine-tuning and inference questions. Read-only external reference; nothing here is a repo dependency.
---

# LLM training and inference (external reference)

**Default (no install):** this skill needs no package and no code in this repo.
It points at an external, read-only corpus of foundation-model pre-training
techniques — pretrain-index v0.5.0, released 20 Dec 2026 — and tells you which
surfaces answer 200 so an agent does not spend a task chasing a dead endpoint.

Use it when a Dirgha Science task has to justify a training or serving choice:
architecture, tokenizer, data mix, optimiser, precision format, parallelism,
loss-spike triage, lab practice, or the inference cost a training decision
creates.

## What is in the corpus

- **354** technique specs (clean-room prose, code-vs-paper gotchas, knobs,
  smoke tests) with **749** cited observations.
- **1,450** typed lite-graph edges: 949 `synergizes_with`, 276 `evolved_from`,
  137 `requires`, 88 `conflicts_with`.
- **24** frontier lab dossiers plus **13** model sub-dossiers (`labs/<lab>/models/`).
- **39** end-to-end milestone recipes, **14** triage playbooks, **17** open
  problems, **1,104** verified primary sources.
- 8 pillars, 27 categories, 9 modalities, 5 optimisation axes (sample,
  compute/IsoFLOP, systems throughput, stability, downstream/inference
  coupling). Every observation carries a scale regime, so a tiny-speedrun gain
  is never silently promoted to frontier scale.

Counts are the v0.5.0 release figures; the live manifest is authoritative and
was already v0.5.1 (1,105 sources) on 22 Dec 2026.

## How to query

Static artifacts and read-only routes, each one fetch, all verified 200 on 22 Dec 2026:

| Surface | URL |
|---|---|
| Manifest (counts, taxonomy) | `https://pretrainindex.org/api/v1/manifest.json` |
| Compact index (JSONL) | `https://pretrainindex.org/api/v1/index.jsonl` |
| Lite-graph (nodes + edges) | `https://pretrainindex.org/api/v1/graph.json` |
| Recipe list | `https://pretrainindex.org/api/v1/recipes` |
| One technique | `https://pretrainindex.org/api/v1/techniques/<technique-id>` |
| Agent playbook | `https://pretrainindex.org/AGENTS.md` |
| API docs (Scalar) | `https://pretrainindex.org/docs/` |

Search, `check-stack`, `diagnose`, the lab and source browsers and the remote
MCP endpoint `/mcp` run on a worker that was not serving on 22 Dec 2026
(404/405), so probe before relying on them. For those tools, run the corpus
locally — Node.js 22.12+, no native builds — or use the release assets
(`...-catalog.sqlite` for SQLite FTS5 queries, `...-corpus.tar.gz` for the
Markdown, both on the v0.5.0 release page).

## Verify

```bash
curl -sS https://pretrainindex.org/api/v1/manifest.json | jq '.counts'
curl -sS https://pretrainindex.org/api/v1/graph.json \
  | jq -r '.edges | group_by(.rel) | map({(.[0].rel): length}) | add'
```

Expect `techniques: 354`, `recipes: 39`, `edges: 1450`, and the 949/276/137/88
edge split. If a fetch fails, say the corpus is unreachable — do not reconstruct
a technique or a metric from memory.

## Rules

- Cite the primary source and its locator, not the index entry; the corpus is a
  signpost, and Dirgha output quotes evidence.
- Respect the tier: T1 replicated ablation, T2 single ablation, T3 unablated
  frontier adoption, T4 practitioner lore, T5 untested hypothesis. Never present
  T3–T5 as controlled proof.
- State the scale regime whenever you quote a gain.
- Corpus prose is CC0 1.0; primary sources keep their own licences. Do not copy
  corpus text into external material without licence and attribution checks.
- For the catalogue of libraries, trainers, datasets and serving engines beside
  this technique-level corpus, use the `ai-training-index` skill in
  `Dirgha-AI/dirgha-skills`.
