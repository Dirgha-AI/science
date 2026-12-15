# Animation plan: motion system for Science/Labs visuals (2026-12-15)

Companion to `docs/UIUX-STORYBOARD.md` (palette/type) and
`docs/assets/demo/` + `docs/assets/diagrams/` (rendered stills).
House style = dirgha.ai editorial: warm paper, rust accents, calm motion.

## Principles

1. **Motion explains, never decorates.** Every animation shows a
   transformation (input → gate → output), a measurement growing, or a
   loop closing. No bouncing logos, no particle dust.
2. **Deterministic timing.** Animations are keyed to VO beats (durations
   in `science-demo.srt`); the same render reproduces frame-identical
   video. No wall-clock randomness.
3. **Reduced-motion safe.** Every animated sequence has a static
   equivalent frame (the committed PNGs); players honor prefers-reduced-motion
   by holding stills.
4. **Proof before polish.** Numbers count up only to measured values;
   bars grow only to measured heights; nothing animates past evidence.

## Motion tokens

| Token | Value | Use |
|---|---|---|
| `--ease-out` | `cubic-bezier(.22,1,.36,1)` | Card entrances, diagram draws |
| `--ease-in-out` | `cubic-bezier(.65,0,.35,1)` | Loop transitions, gate pulses |
| `--dur-fast` | 240ms | Icon swaps, chip highlights |
| `--dur-med` | 480ms | Card entrances (stagger 80ms) |
| `--dur-slow` | 900ms | Chart bars, counters |
| Stagger | 80ms per sibling | Workflow steps left→right |
| Crossfade | 300ms | Scene changes (no cuts mid-sentence) |

## Per-beat animation map (VO final script timing)

| Beat | Visual | Animation |
|---|---|---|
| 1 Problem | Today/Tomorrow cards | Tomorrow card border draws in (rust stroke), chips pop staggered |
| 2 Checks | Tumour ⇄ healthy flow | Arrows pulse once; checklist ticks appear sequentially |
| 3 Platform | 5 module cards | Cards rise staggered 80ms (ease-out 480ms) |
| 4 Talk/memory | Companion cards | Chat bubbles fade in; clash chip highlights amber once |
| 5 Read/check | Big number + gate card | Counter rolls 0 → 1,521,736 (900ms); Kept/Corrected/Dropped chips stamp in |
| 6 Sim loop | MuJoCo clip | Real physics footage; loop arrows rotate once (ease-in-out) |
| 7 Doctor/Science | Receipt card | Hash lines type in mono; ✓ verified stamps last |
| 8 Close | 3 repo cards | Cards rise staggered; final line fades (not slides) |

## Chart animation rules

- Bars grow from axis (900ms, ease-out), values count with bars.
- Hatched "failed" bar never animates to full opacity — pattern fill only.
- Donut segments draw clockwise from 12 o'clock, pass-segment first.
- Workflow chevrons: step lights in sequence matching narration order;
  gate pills fade in after their step.

## Asset pipeline (reproducible)

```
HTML/iife slides (docs/assets/demo/src) --playwright/chromium--> PNG stills
PNG stills + MuJoCo rollout frames -----------------------------> ffmpeg
VO beats (HeyGen Turbo PCM -> WAV, per-beat) --------------------> concat
SRT (sentence-level, proportional timing) -----------------------> burn-in
```
All sources committed; re-render = rerun generators. No stock imagery,
no AI-generated visuals anywhere in the final cut.
