---
name: literature-triage
description: Use when a research question needs a defensible source set before any synthesis — fan out to the live connectors through the retraction-aware `research` verb, dedupe by DOI-or-bibliography identity, rank the survivors under a rule you record, and name every excluded source and why it was dropped.
---

# Literature triage

Triage is the step between "a search returned 40 hits" and "these 12 records may
support a claim". It is a record, not a recollection: afterwards a reader can see
what was found, what was merged, what was dropped and why.

## When to use

- A question will be answered from literature and the sources must survive review.
- Two connectors disagree about coverage and you need one deduped set.
- A referee asks "why did you not cite X" and the answer has to be a record, not memory.

For browsing, do not use this. The `research` verb takes a question; if there
is no question yet, form one first.

## The four records triage produces

| Record | Where it lives | What it proves |
|---|---|---|
| Found | `run.json` → `sources` | which connector returned what, per subquestion |
| Merged | each kept record's `sources` list | the same work from two databases is one citation |
| Dropped | `run.json` → `excluded_sources` | retracted and paratext sources, with the evidence string |
| Kept | `evidence-map.json` | only what a synthesis is allowed to cite |

## Workflow

1. **Search with the live connectors.** Europe PMC for abstracts, arXiv for
   preprints, OpenAlex for identity and retraction status:

```bash
python -m dirgha_science.cli research "does X cause Y in Z" \
  --connector europepmc --connector arxiv --connector openalex \
  --mailto you@example.org --max-results 25 --out runs/triage --key-file key.bin
```

   `--subquestion` (repeatable) replaces the derived decomposition.
   `--mailto` puts OpenAlex on its polite pool. The run needs no synthesizer
   yet: without one it returns `status="awaiting_synthesis"` and an
   `evidence_map` of `null`, which is the correct state before triage ends.

2. **Read the exclusions before the survivors.** They are the part of the
   record a reviewer checks first:

```bash
python -c "import json; d=json.load(open('runs/triage/run.json')); print(json.dumps(d['excluded_sources'], indent=2))"
```

   A retraction is kept as a record, not rerun away. Its `reason` carries the
   connector, field and DOI that flagged it, e.g.
   `retracted (openalex:is_retracted=true doi=10.0000/fixture.retracted.1)`.
   Quote that string in the methods section; "we excluded some papers" is not
   a record. A *correction* is the opposite case: the paper stands, so it stays
   in the set and the notice rides into the synthesis prompt as a caveat.

3. **Dedupe and rank, and record the rule.** Identity is DOI first, then
   lowercased whitespace-collapsed title + year + first author, then url
   (`labs/deepresearch.py: identity_key`). That order is why a preprint and its
   journal version collapse instead of becoming two citations. Ranking is a
   declared rule — state it (`peer-reviewed-then-citations`, say) and keep it
   with the ranking, because a different rule is a different triage.

4. **Verify before anyone reads the map:**

```bash
python -m dirgha_science.cli verify runs/triage --key-file key.bin
```

   `trust` must read `ed25519-verified`, or `hmac-verified` for a dev key.
   `chain-only` is not evidence and the CLI refuses it by default.

5. **Only then synthesise** — `--synthesis-json` from output you have checked,
   or `--synth-cmd` for a command that reads the prompt on stdin and writes raw
   JSON to stdout.

## Refusals

- Do not cite a record that is not in `evidence-map.json`, whatever the abstract says.
- Do not re-add a source that `excluded_sources` names, in any form, including
  as a secondary citation of its retraction notice.
- Do not report a source count from memory: the number comes from the run
  record's `sources` and `excluded_sources` lengths.
- Do not rank without recording the rule, and do not triage without
  `--key-file`: an unsigned run leaves the next reader only your word.

## Eval

`py tools/skill_evals.py --skill literature-triage` runs five cases offline:
a retracted DOI is dropped with its evidence string, a preprint and its journal
version collapse to one kept record carrying both sources, paratext is dropped
as paratext, a clean set invents no exclusions, and ranking without a declared
rule is refused. The retraction and identity steps call the engine modules, so
a change in `dirgha_science.labs` that breaks the contract fails the eval.
