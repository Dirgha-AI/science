# Gemini critique & refinement (retrieved 6 Dec 2026 via browser)

Source: Gemini (Google Chrome, user tab) harsh-editor pass on
VO-SCRIPT.md + STORYBOARD.md. Verbatim substance; applied to both docs.

## Ruthless critique by audience
- Investors: opens with $831M stat, ends "ready for pilots" without naming
  buyer/budget; Shot 6 looks like a Kaggle clone vs enterprise infra.
- Jury: "electron volts — Hartree units" self-correction signals not
  knowing basic chemistry units (1 Ha ≈ 27.2 eV); VO never mentions the
  two improvements shown on screen (0.8181, 0.4727→0.9996).
- Developers: "hash-chained and signed" is table stakes (Git does that);
  lead harder on pre-run conformance — sharpest differentiator. Expect:
  how do you stop evaluator gaming / environment drift?
- End users: crypto-adjacent terms heavy, workflow light — a lab PI won't
  know how it plugs into their scripts Monday morning.

## Overclaims flagged (all fixed)
- "electron volts — Hartree units" — jury-killer; cut eV entirely.
- "real science, not toys" — defensive; removed.
- Duplicate slogan ("science is funded…" + "trust is missing layer") — kept one.
- "The receipt decides who is right" — overclaim (receipt proves integrity/
  reproducibility, not truth) → "The signed receipt verifies the result."
- Typo in submitted prompt ("goood") — fixed in our docs regardless.

## Applied changes
VO: single slogan, Hartree-only numbers, "Only then" sequencing, receipt
wording softened, ~175 words. Storyboard: Shot 1 ≤4s over live terminal;
Shot 2 red/green gate text; Shot 3 gain overlay (corrected baseline
0.7933); Shot 4 hold failure 2s; Shot 5 highlight Qualtran/Azure sources;
Shot 6 explicit Grover overlay; Shot 7 kill diagram → name+URL+verify cmd.
