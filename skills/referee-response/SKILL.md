---
name: referee-response
description: Use when a referee report, reviewer comment set or editor decision has to be answered — map every comment to a point in the response, ground each point in the evidence map's record ids, and refuse to write a rebuttal sentence that no record supports.
---

# Referee response

A rebuttal is not an argument, it is a mapping: every comment the referee made
gets a point, every point names the record it rests on, and the mapping is
complete or it is not sent. The hardest part is not writing well, it is
resisting the sentence you cannot evidence.

## When to use

- A referee report has arrived and a point-by-point response is due.
- An editor asks whether a revision addressed a specific concern.
- A co-author proposes "we can argue that..." and the argument has no record.

## The response record: `response.json`

```json
{
  "revision": "R1",
  "comments": [{"id": "R1.1", "text": "...", "verdict": "accepted", "point": "..."}],
  "points": [
    {
      "comment_id": "R1.1",
      "verdict": "accepted",
      "text": "We added the missing control; the new run is <run-id>.",
      "evidence_ids": ["c3", "c7"],
      "change": {"where": "Sec. 3.2", "artifact": "runs/<run-id>/evidence-map.json"}
    }
  ],
  "unanswered": []
}
```

`unanswered` must be empty before the letter goes out. A verdict is one of
`accepted`, `partly-accepted`, `declined` — and a declined point still cites the
record that justifies declining (the scope statement, the irreconcilable
measurement, the data that does not exist).

## Workflow

1. **Number the comments exactly as the referee did.** `R1.1`, `R1.2`, ... A
   renumbered comment is a comment you can silently drop.
2. **Load the evidence map from the verified run**, not from memory:

```bash
python -m dirgha_science.cli verify runs/<name> --key-file key.bin
python -c "import json; m=json.load(open('runs/<name>/evidence-map.json')); print([c['id'] for c in m['claims']])"
```

   Those ids are the only ones a point may cite. If a reviewer asks for
   something the run never tested, the honest verdict is `declined` plus what
   you would need to test it.
3. **Write one point per comment, in the referee's order.** Quote the comment,
   then the response, then the evidence ids, then the change made and where.
4. **Run the check** before sending:

```bash
py tools/skill_evals.py --skill referee-response
```

   It refuses an unanswered comment, a point with no evidence id, a point
   citing an id the map does not have, and a declined point that cites nothing.
5. **Record where the change landed.** "We have addressed this" with no
   section number and no artifact is the sentence referees distrust most.

## Refusals

- Never claim a new experiment, analysis or figure that is not in the evidence
  map with its run id.
- Never answer a comment by merging it with another to save a point.
- Do not cite a retracted work in a rebuttal — the ingest already knows which
  ones are, and citing one costs the response its credibility.
- Do not state a number the evidence map does not carry; a rebuttal figure is
  still a figure.

## Eval

`py tools/skill_evals.py --skill referee-response` runs five cases offline: a
complete two-comment report maps to two points with resolved ids, an unanswered
comment is refused, a point with no evidence id is refused, a point citing an
absent id is refused, and a declined point with no evidence is refused.
