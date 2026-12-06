# Demo storyboard — jury / developer / user friendly (90 seconds)

Refined via Gemini critique (docs/GEMINI-REFINEMENT.md). Rule for every
shot: claim on screen AND reproducible by the viewer with the shown
command. No stock footage, no invented numbers. Correction applied:
circpack5 baseline is 0.7933 (0.7854 is circpack-mini's conformance).

| # | Time | Visual | On-screen text | VO cue | Proof artifact |
|---|---|---|---|---|---|
| 1 | 0:00–0:04 | Hook text over dimmed live terminal (not black screen) | "Can your AI scientist prove what happened?" | Hook line | — |
| 2 | 0:18–0:33 | Terminal: `conformance circpack-mini`, red/green contrast | PRE-RUN CONFORMANCE: Baseline 0.7854 PASS · Broken −44.91 REJECTED | evaluator gate | examples/circpack-mini |
| 3 | 0:33–0:40 | Run circpack5 + verify | circpack5: 0.7933 → 0.8181 · SIGNED & VERIFIED | autonomous gain | science-runs/circpack5 |
| 4 | 0:40–0:48 | Tamper one byte → verify FAILS, hold red 2s → restore → passes | "one byte breaks the chain" | tamper moment (hold!) | tests/test_redteam.py |
| 5 | 0:48–1:04 | Inspector UI over science-runs: H2O evidence pack, highlight source citations | CCSD −75.0121 Ha · 1,086 JW terms · 508,800 physical qubits | real science | examples/quantum-pack/evidence.json |
| 6 | 1:04–1:13 | Problems board + Grover solve | Grover: 0.4727 → 0.9996 · Verified Receipt | receipt verifies | PROBLEMS.md |
| 7 | 1:13–1:30 | End card ONLY: name + repo URL + one-line verify command (no diagram) | "Verify it yourself" | close | docs/PITCH-DECK.md |

## Audience notes
- **Jury/investors:** shots 1, 4 (held 2s), 7 carry the argument.
- **Developers:** shots 2, 3, 6 show real CLIs they can run today;
  lead with the pre-run conformance gate — sharpest differentiator.
- **Users/founders:** shot 5 shows a purchasable outcome; shot 6 shows
  anyone can host/solve. Avoid crypto jargon in VO; show workflow.

## Recording checklist
- [ ] Fresh terminal, 160% font, no secrets in shell history view
- [ ] All runs pre-executed once (no live flake risk); tamper demo uses a COPY
- [ ] Numbers on screen match VO-SCRIPT.md exactly (0.7933 ≠ 0.7854)
- [ ] End card holds 3s for screenshot/QR pause
