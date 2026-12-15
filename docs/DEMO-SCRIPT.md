# Demo script (60 seconds, Science + Labs)

Narration for the terminal demo (`science-demo.mp4`, rendered from real
command output — no staged footage):

1. "This is Dirgha Science: research you can check, not just read. Every
   run is sealed by an evaluator the agent cannot modify."
   *Screen: title card.*
2. "Conformance first: the baseline program must pass, the broken control
   must fail. Medical evidence: baseline 1.0, broken 0.0."
   *Screen: `conformance examples/medical-evidence` output.*
3. "Same discipline for physical simulation: a sealed pipette sim where
   fabricated actions score zero." *Screen: lab-simulation conformance.*
4. "Now the full loop on an open research pattern — public sources
   hash-archived, synthesis verifier-gated, hypotheses ranked, a
   simulated campaign, an independent reviewer, and a signed receipt."
   *Screen: showcase summary lines.*
5. "And the hero run behind it: one SubQ Savant request read 1,521,736
   tokens of the PCOS corpus; the deterministic verifier kept 10 quotes,
   corrected 2, dropped 1 — before any clinician sees a word."
   *Screen: hero lines.*
6. Close card: repo URL + #BuiltWithSavant.

## Traps to avoid on camera

- Never say "diagnoses", "recommends treatment", or "clinically validated".
- Never claim 2.5M verified tokens; the largest validated run is 1,521,736.
- Never show patient data; every clinical fixture here is fictional.
- The Yash/PopVax pattern is a demonstration pattern with credit — not an
  affiliation and not their data (see docs/SHOWCASE.md guardrails).

## Reproduce the demo yourself

```bash
python3 -m dirgha_science.cli conformance examples/medical-evidence
python3 -m dirgha_science.cli conformance examples/lab-simulation
python3 -c "from dirgha_science.labs.showcase_yash import run_yash_showcase; print(run_yash_showcase())"
```
