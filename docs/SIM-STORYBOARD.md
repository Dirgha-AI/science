# Simulation storyboard + honest status (2026-12-15)

## MuJoCo workcell storyboard (16s demo, rendered from a real rollout)

| Time | Shot | What it proves |
|---|---|---|
| 0–3s | Title card | Branding: Dirgha Science Labs |
| 3–13s | 2-link pipette arm (MuJoCo physics, analytic IK) visits 4 wells: approach → descend → release droplet (free-fall physics) → retreat | Sealed-sim execution: program proposes targets, physics scores them |
| 13–16s | End card with repo URL | CTA |

Provenance: MuJoCo 4.1.0 (disposable venv, not installed into the repo),
hand-written MJCF workcell (table, plate, 2-link arm, free droplet),
deterministic qpos control + physics stepping, EGL offscreen rendering.
Droplet ends resting at z≈0.81 on the plate. Known wart: first frames show
a harmless NaN-propagation warning from the droplet's initial free-fall
before parking logic engages — visible only in logs, not frames.

Upgrade path (in order): PyLabRobot simulator drivers behind the same
Instrument seam → Opentrons `simulate` protocol checks → MuJoCo Menagerie
arm models (per-model licence check) → Gymnasium-Robotics manipulation
envs. Contract (JobSpec → sealed score) unchanged at every step.

## Honest status: fake / not done / still open

### Deliberate stand-ins (labeled fake in code, never claimed real)

- `FakeBackend` molecules, `FakeConnector` search, fake synthesizers in
  showcases, `FakeProvider` scheduler double: test doubles with explicit
  "fake" naming; rankings from FakeBackend must never be quoted as chemistry.
- Simulated instruments in campaign/showcase tests: stand-ins for hardware,
  replaced by adapters when hardware exists.
- Demo videos: rendered from real command output/physics rollouts, but
  they are *rendered cards*, not screen recordings of a terminal session.

### Not done (honest gaps)

- Cloud/GPU dispatch: providers deny by design (no credentials); no billed
  job has ever run. ComputeSDK free pool = noted backlog only.
- DL imaging: route is `external:pending`; MONAI/nnU-Net not installed.
  PyRadiomics/lifelines/RDKit adapters are lazy and fail closed (present-path
  tests fake-verified, live paths skip).
- Deep-research live synthesis wired only via the SubQ transport in the
  personal-lab runner; Science's loop synthesizer is injected (fake in tests).
- Console: skeleton + live adapter; no running UI server, no screenshot gate.
- Sancho (product repo) integration: T12 slice exists in Labs; main Sancho
  still shows the REPLAY synthetic brief. No merge has happened.
- FHIR CI workflow file exists locally but is **unpushed** (token lacks
  `workflow` scope); validator was run locally instead (0 errors).
- Parity harness rows 3–7/10/11/17–19/24/25/30 report `not_run` by design —
  their gates exist as unit tests (suite green) but the harness does not
  execute them; do not quote harness counts as gate coverage.

### Still open (owner actions)

1. SubQ X post + entry form for Science (deadline Wed 16 Dec 13:29 IST).
2. `gh auth refresh -s workflow` → push FHIR CI commit.
3. Install approvals (medical venv backends), cloud keys, PR2M definition.

## DeepMind reference point

Google DeepMind's GNoME proposed 2.2M crystal candidates; Berkeley's
A-Lab robot lab synthesized 41 claimed new inorganic materials
(Nature 2023), with later studies questioning parts of the discovery
claims. That arc — propose → robotic make → measure → learn, plus
post-hoc verification disputes — is precisely the gap Science/Labs fills:
sealed scoring and signed receipts *before* discovery claims are believed.
