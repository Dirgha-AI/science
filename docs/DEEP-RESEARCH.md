# Deep research: the `research` verb (2026-12-23)

`dirgha-science research` runs the deep-research loop in
`dirgha_science/labs/deepresearch.py` as a first-class verb. Before this, that
loop was reachable only from tests and two scripts (`labs/parity.py`,
`labs/showcase_yash.py`), so a user asking the CLI for deep research got a
launcher that believes it is running a feature it does not carry.

## Flow

```text
question + subquestions
  -> MultiConnector.search()      fan out to Europe PMC / arXiv / OpenAlex
  -> identity dedupe              sha256 over DOI, else title+year+first author
  -> archive_sources()            sha256 of the text, dedupe by hash, keep provenance
  -> build_prompt()               the ContextDesk citation contract
  -> synthesizer                  now (--synthesis-json / --synth-cmd) or never (deferred)
  -> verify_evidence_map()        every quote kept / corrected / dropped
  -> core schema check            the verified map is shaped like a citation contract
```

Nothing is fabricated. With no synthesizer the run stops after collection and
records `status="awaiting_synthesis"`. A synthesizer that raises or returns
unparseable output records `status="synthesis_failed"`. An invented quote is
dropped from the map, not merely flagged, and the verdict says which.

## Connectors

| `--connector` | Endpoint | Abstract | Identity fields filled |
|---|---|---|---|
| `europepmc` | `europepmc/webservices/rest/search` (`resultType=core`) | `abstractText` | `doi`, `pubYear`, `authorString` |
| `arxiv` | `export.arxiv.org/api/query` (Atom XML) | `<summary>` | year from `<published>`, `<author><name>` |
| `openalex` | `api.openalex.org/works?search=` | `abstract_inverted_index`, rebuilt | `doi`, `publication_year`, `authorships[].author.display_name` |

All three use `urllib` from the standard library and no third-party client.
Pass `--mailto` to join OpenAlex's polite pool.

OpenAlex serves abstracts as an inverted index (word -> positions).
`reconstruct_abstract` sorts the words back into position order and raises on a
malformed index -- an empty object, a word mapped to anything but a non-empty
list of non-negative integers, two words claiming one position, or a gap in the
positions. A silently half-rebuilt abstract would be quotable downstream, and a
quote is checked against the text the corpus record was built from.

## Dedupe identity rule

Two hits are the same work when their **DOI matches**, and only when neither has
a DOI falls back to lowercased/whitespace-collapsed title + year + first author,
hashed with sha256.

- The DOI is an assigned persistent identifier two databases agree on,
  independently of how each renders a title or which year it files an on-line
  first article under.
- The fallback is a tuple rather than the title alone because one title appears
  across preprint, conference and journal versions with different years;
  treating those as one work would hide a version conflict.
- Dedupe is never on the retrieved text: one paper served by two databases
  arrives with two different abstracts (truncation, markup, section joins), so
  text equality finds almost nothing.

A merge keeps the first connector's url/title/text verbatim and records every
connector that returned the work in `sources`, so the manifest still names its
provenance. A connector that fails is recorded in `collection.errors` (with its
HTTP status) instead of aborting the fan-out.

Honest limit: the first-author component is compared as the connector reported
it, so `"Lovelace A"` and `"Ada Lovelace"` do not match on the fallback path.
Records without a DOI collapse only when both connectors name the author the
same way.

## Deferring synthesis

```bash
dirgha-science research "does sleep restriction raise insulin resistance?" \
  --subquestion "sleep restriction insulin sensitivity trial" \
  --connector europepmc --connector arxiv --connector openalex \
  --out runs/research/sleep
# exits 2, status awaiting_synthesis, writes prompt.md

# any model, any time later:
dirgha-science research "does sleep restriction raise insulin resistance?" \
  --synthesis-json answer.json --out runs/research/sleep
```

`prompt.md` is byte-for-byte the prompt a synthesizer would have been given.
Deferral is a recorded state with its own exit code, not a quiet success.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | synthesised, every citation verified, map matches the core schema |
| 1 | bad input: unreadable `--synthesis-json`, two synthesis sources, unknown connector |
| 2 | `awaiting_synthesis`: sources archived, synthesis deferred |
| 3 | `synthesis_failed`, unresolved citations after verification, or a map that fails the core schema |

## Artifacts

`--out DIR` (default `runs/research`) receives:

- `run.json` - question, subquestions, connector stats, status, archived source
  manifests, verify report, counts (kept / corrected / dropped), schema errors;
- `prompt.md` - the synthesis prompt;
- `evidence-map.json`, `verify-report.json` - only once synthesis happened.

## Making a run tamper-evident

`--key-file PATH` (an Ed25519 private key, PEM or 32 raw bytes) asks the run to
be checkable. The verb then writes two more files:

- `manifest.json` - `run_id`, `status`, and every artifact above pinned by its
  sha256 and byte count;
- `receipt.json` - the manifest signed with the Ed25519 writer in
  `labs/receipts.py` (canonical JSON, sorted keys, base64 signature and public
  key). There is no second signing format.

```bash
dirgha-science research "does the archive preserve wording" --out runs/r1 --key-file key.bin
dirgha-science verify runs/r1 --key-file key.bin    # 0 intact, 1 tampered
dirgha-science verify runs/r1 --pub-key-file key.pub
```

A run is intact only when three things agree: `manifest.json` is the payload
that was signed, the signature verifies under the key you supply, and every
pinned artifact still hashes to its pinned digest. `verify` names which broke,
and exits non-zero for each: `manifest mismatch`, `wrong key: receipt signed by
ed25519-… but the verification key is ed25519-…`, `signature invalid`,
`missing artifact`, `size mismatch`, or `sha256 mismatch: run.json hashes to …,
the signed manifest pins …`. The embedded public key is never trusted on its
own: without `--key-file`, `--pub-key-file` or `--trust-store` verification
fails with `no verification key`.

Without `--key-file` the run stays unsigned: `manifest.json` is still written
(digests only), no `receipt.json` appears, and the verb prints `UNSIGNED` on
stderr. An unsigned run verifies as `missing receipt.json` rather than passing.

## Schema split behind this

The citation contract moved out of `labs/contextdesk/schemas.py` into
`schemas_core.py` (domain-neutral) and `schemas_clinical.py` (the dossier
sections). `schemas.py` re-exports both, so existing imports are unchanged, and
the clinical `EVIDENCE_MAP_SCHEMA` keeps its `$id`
(`urn:contextdesk:evidence-map:0.1`) and its exact values: a canonical-JSON
sha256 of the schema is pinned in `tests/labs/test_research_cli.py`, so any
drift fails a test rather than an old artifact.

The core map (`core_evidence_map_schema()`) drops what only a clinical prompt
asks for - graded explanations and study-type labels - because a research
synthesizer is told to cite, not to grade. Validating a correct research map
against the clinical schema would reject it.

## Limits

- Abstracts only. No full text, no pagination: one request per connector per
  subquestion, `--max-results` per connector.
- No retry/backoff on 429; a failed connector is reported, not retried.
- Live connectors are not exercised in CI. `tests/labs/test_connectors.py` gates
  its live smokes behind `RUN_LIVE_CONNECTORS=1`.
- The TypeScript `dirgha science` launcher still starts a vendored snapshot with
  no `labs/`; pointing it at this verb is a separate change. The verifier is
  never re-implemented outside Python.
