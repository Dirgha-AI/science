# UI/UX + storyboard: one visual system, one story

## Color system (extracted from shipped demo assets, now canonical)

| Token | Hex | Used for |
|---|---|---|
| Ink / terminal bg | `#12141C` | Demo video bg, console dark surface |
| Panel | `#262834` | Window chrome, cards |
| Amber (primary accent) | `#FFB86C` | Titles, hero numbers, Science banner accent |
| Green (verified) | `#50FA7B` | PASS lines, verified states only |
| Cyan (commands/links) | `#8BE9FD` | Commands, repo URLs, links |
| Text | `#F8F8F2` | Body text on dark |
| Dim | `#8C96AA` | Secondary text, metadata |
| Danger (refused) | `#FF5555` | Refused/blocked states ONLY (matches Lokahi demo) |

Rules: green means *verified* (never decorative); red means *refused*
(never alarming elsewhere); amber is the single brand accent; all state
color is paired with text/icons (color never the only signal).
Typography: monospace (DejaVu Sans Mono / system mono) for evidence and
terminals; bold sans for titles. Consistent with the Science banner v2
and the rendered demo videos.

## Storyboard (the full 60-second story, frame by frame)

| # | Frame | Visual | Narration |
|---|---|---|---|
| 1 | Title card (dark, amber title) | "Dirgha Science — research you can verify" | "Autonomous research is only useful if anyone can check it." |
| 2 | Terminal: conformance medical-evidence | `passed: true, 1.0 / 0.0` in green | "Sealed evaluators: baseline passes, broken control fails — by construction." |
| 3 | Terminal: conformance lab-simulation | same, green | "Same discipline for simulated hardware: fabricated actions score zero." |
| 4 | MuJoCo workcell clip | Arm dispenses into wells, droplet falls | "Propose, simulate, measure — physics you can replay, seed by seed." |
| 5 | Showcase summary lines | synthesized / verify ✓ / review approve / receipt ✓ | "The full loop on a real open-research pattern: archives, hypotheses, campaign, reviewer, receipt." |
| 6 | Hero metrics | 1,521,736 tokens · verifier 10/2/1 · $0 | "One request read the whole corpus. Every quote re-checked. $0." |
| 7 | Safety card | "Not a medical device. Clinician keeps the pen." | Trust close, no claims beyond artifacts. |
| 8 | End card | repo URL cyan + #BuiltWithSavant amber | CTA. |

Assets: `science-demo.mp4` (frames 1–3, 5–8, terminal-rendered) +
`mujoco-workcell.mp4` (frame 4, real physics rollout), poster PNGs in the
owner's demo folder. No stock footage, no AI-generated imagery: every
frame is pulled from executed commands or the simulator.

## Console/UI rules (from DIRGHA-WORKS E1–E5, restated as design law)

1. Five questions visible at the moment of action, in order, fixed.
2. Exact human words in blockquotes, escaped only — never summarized.
3. Refused is red + final + unfixable-by-approval; expired windows block.
4. Halt is always visible, always recorded; unrecorded halt renders a warning.
5. Buttons inert until live wiring is real; availability is machine-readable
   (`data-approve-available`) so tests, not pixels, carry the claim.
