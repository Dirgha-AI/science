# Showcase proposal: what we show, and the Yash pilot (deep study)

## The 60-second showcase (SubQ entry demo)

1. **The claim:** autonomous research is only useful if anyone can check
   it. Science seals evaluators; Labs executes under placement policy.
   (*Screen: Science README banner + conformance.*)
2. **The hero number:** one Savant request read 1,521,736 tokens of the
   PCOS literature corpus — no chunking, no RAG — and a deterministic
   verifier re-checked every quote (10 kept, 2 corrected, 1 dropped).
   (*Screen: evidence/ run + verify report.*)
3. **The full loop:** evidence gaps → ranked hypotheses → sandboxed
   campaign (simulated instrument) → signed receipt → cited report →
   independent reviewer. (*Deterministic showcase.*)
4. **The pilot pattern — PopVax's Yash project, studied deep:** an open,
   versioned, community-audited personalized-medicine research program
   run through the identical loop offline (`labs/showcase_yash.py`).

Close: "Not a medical device. No diagnosis. The clinician keeps the pen —
and the receipt proves what the machine claimed."

## The Yash pilot, studied deep (verified 2026-12-15 from popvax/yash)

PopVax's RNA Foundry developed a personalized mRNA cancer vaccine for
Yashdeep Bindal with his consent, in the open: tumour/matched-normal
sequencing data and designs published for external audit; contributions
closed Dec 2026 toward manufacturing; repo retained as a public
verification reference. Design evolution (all retained for comparison):

| Design | Evidence base | Regions | Protein | Status |
|---|---|---:|---:|---|
| initial | tumour-only DNA | 29 | 852 aa | comparison |
| design-2 | paired tumour + matched-normal WBC DNA | 24 | 724 aa | comparison |
| design-3 | + Guardant plasma VUS additions | 30 | 885 aa | comparison |
| **design-4 (lead)** | + PR #8/#9/#12 community audit gates | **22** | **673 aa** | lead |

Design #4 composition: 18 mutation-derived, 1 splice-derived, 1 CTA/self,
2 `CDH1::NRG1` fusion regions; 26 SEC + 550 antigen + 42 linker + 55 MITD
amino acids; 2,162 nt known RNA segment; PolyA explicitly unspecified.
Community audits incorporated: PR #8 allele calibration (per-allele nM
offset, HLA-C concentration), PR #9 strand-strict alternative (KCTD19
excluded on 0/2 coding-strand evidence, TJP2 rescued on 29/0),
PR #12 read-level audit (HLA-B multi-jump bug, splice artifacts, gDNA-like
CTAs, HLA-I LOH, dedup). Tooling: `yash-vaccine verify/reproduce/compare`
offline by default; raw reruns require Modal inputs + explicit `--execute`;
checksums kept intact.

## How the pilot maps onto Science/Labs (showcase_yash.py)

| PopVax pattern | Labs mechanism demonstrated |
|---|---|
| Published datasets with provenance (collector, date, files) | Hash-archived sources with URL/title/sha256 manifest |
| Versioned designs retained for comparison | Hypothesis queue + campaign steps, hash-chained |
| Community PR audits incorporated into next design | Reviewer findings gate the report; hypotheses ranked by novelty/support |
| Offline verify/replay by default; explicit execute for raw reruns | Fail-closed providers; receipt-bound steps; no network in verify |
| Honest incompleteness (PolyA unspecified) | Gaps section rendered explicitly; verifier drops unverified claims |

## Guardrails (non-negotiable)

- **No raw patient data.** The showcase uses only short public
  project-description facts from PopVax's READMEs (credited inline with
  URLs). His BAM/FASTQ sequencing files are never fetched or used.
- **No clinical claims.** No diagnosis, treatment, or efficacy statement
  about any person or product; the fictional-composite stance applies.
- **No affiliation implied.** PopVax is credited as source project; this
  is a pattern demonstration, not their science reproduced.

## Demo assets checklist

- [ ] Terminal: `conformance examples/medical-evidence` (1.0/0.0)
- [ ] Terminal: `conformance examples/lab-simulation` (1.0/0.0)
- [ ] Terminal: `conformance examples/medical-imaging` (1.0/0.0)
- [ ] PCOS run + verifier lines (evidence/)
- [ ] `run_yash_showcase()` summary print (7 sources, reviewer approve)
- [ ] Science README banner screenshot
