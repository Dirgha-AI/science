# Existing simulation labs (verified 2026-12-15)

Open-source simulation infrastructure others have already built for
lab-loop execution, verified via the GitHub API / raw file checks today.
Ordered by directness of fit to Labs (JobSpec execution + campaign loop).

| Project | Licence | What exists | Fit |
|---|---|---|---|
| PyLabRobot (`PyLabRobot/pylabrobot`, 684★) | MIT | Per-vendor **simulator drivers** (Hamilton STAR/PEP, Tecan, Formulatrix Mantis, Brooks, BMG simulators) + simulator user guide; machine-agnostic LiquidHandler/deck/layout model shared between sim and hardware backends | **Best adapter target**: one protocol definition runs against simulator backends today, hardware backends later — exactly our campaign Instrument seam |
| Opentrons (`Opentrons/opentrons`, 544★) | Apache-2.0 | Protocol engine with `api/src/opentrons/simulate.py` (verified present on `edge`) — protocols can be simulated without a robot | Reference for protocol-level simulation; adopt as Flex/OT-2 backend only |
| Gymnasium Robotics (`Farama-Foundation/Gymnasium-Robotics`, 1,925★) | MIT | MuJoCo RL environments (Fetch, Shadow Hand, Panda arm pick-and-place…) | Robot-arm manipulation sims if a workcell twin needs learned control; heavier than our sealed-scorer tasks |
| MuJoCo Menagerie (`google-deepmind/mujoco_menagerie`, 4,594★) | NOASSERTION (per-model licences vary) | Curated MJCF robot models for MuJoCo | Model library for a future workcell twin; check licence per model before use |
| Science `examples/lab-simulation` (ours) | Apache-2.0 | Deterministic 2D pipette sim, sealed evaluator, conformance 1.0/0.0 | The no-install baseline; contract identical to a future MuJoCo backend |

## Showcase: full vision executed today (no installs)

`dirgha_science/labs/showcase.py` runs the whole story offline against the
fake-simulator seam — hypothesis queue ranked by novelty → closed-loop
campaign with simulated instrument → citation-verified report → signed
receipt — deterministically (`test_showcase.py`). Swapping the instrument
callable for PyLabRobot simulator drivers (or a MuJoCo twin via
`skills/mujoco/SKILL.md`) changes nothing upstream: that swap is the
physical-lab adapter path recorded in `docs/PHYSICAL-LABS.md`.

## Recommended build order for simulation depth

1. PyLabRobot simulator adapter behind campaign Instrument (MIT, no torch,
   CPU-only) — first external sim-lab integration.
2. Opentrons `simulate` as a protocol-check job kind (Apache-2.0).
3. MuJoCo workcell twin task pack (menagerie arm model, licence-checked per
   model) when a manipulation-shaped task is actually needed.
