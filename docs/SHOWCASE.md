# Showcase proposal: what we show, and the Yash pilot pattern

## The 60-second showcase (SubQ entry demo)

1. **The claim:** autonomous research is only useful if anyone can check
   it. Science records runs under sealed evaluators; Labs executes them
   under placement policy. (*Screen: Science README banner + conformance.*)
2. **The hero number:** one SubQ Savant request read 1,521,736 tokens of
   the PCOS literature corpus — no chunking, no RAG — and a deterministic
   verifier re-checked every quote (10 kept, 2 corrected, 1 dropped).
   (*Screen: evidence/ run + verify report.*)
3. **The full loop, live:** hypotheses from evidence gaps → sandboxed
   campaign (simulated instrument) → signed receipt → cited report →
   independent reviewer. Shown by `labs/showcase.py` deterministically.
4. **The pilot pattern — PopVax's Yash project:** open, versioned,
   community-audited personalized-medicine research
   (`labs/showcase_yash.py`): public sources hash-archived → cited
   synthesis (verifier-gated) → hypothesis queue → campaign → receipt.
   Same loop, real-world shape.

Close: "Not a medical device. No diagnosis. The clinician keeps the pen —
and the receipt proves what the machine claimed."

## Using Yash/PopVax as the pilot example: yes, with guardrails

PopVax developed Yash's personalized mRNA vaccine **in the open with
consent**: sequencing data and versioned designs published for external
audit, community feedback incorporated, contributions closed Dec 2026
moving to manufacturing (`popvax/yash`, verified 2026-12-15).

**What we use:** only short public project-description facts (design-4
summary: 22 antigen regions, 673-aa protein; open-audit model) as fixture
records with source URLs (github.com/popvax/yash, rnafoundry.com/yash).

**What we never use:** his raw sequencing data (BAM/FASTQ, ~13GB+),
anything clinical, any production claim. The demo is a *pattern*
demonstration — open verifiable research — not an affiliation, not a
reproduction of their science, and not medical advice of any kind.
PopVax receives explicit credit in the showcase module and here.

**Why it demonstrates everything:** their loop (sequence → design ->
community review -> manufacture) maps 1:1 onto ours (sources archived ->
synthesis verified -> hypotheses ranked -> campaign measured -> receipt
signed -> report reviewed). One public example exercises deep research,
citation verification, hypothesis generation, sandboxed execution,
receipts, and reporting in a single deterministic run.

## Demo assets checklist

- [ ] Terminal run: `conformance examples/medical-evidence` (1.0/0.0)
- [ ] Terminal run: `conformance examples/lab-simulation` (1.0/0.0)
- [ ] PCOS run + verifier lines (recorded in evidence/)
- [ ] `run_yash_showcase()` summary print
- [ ] Science README banner screenshot
