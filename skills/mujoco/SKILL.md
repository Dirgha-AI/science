---
name: mujoco
description: Install and verify MuJoCo for physics-backed lab simulation (workcell twins). Use only when a workload needs contact/rigid-body physics beyond the deterministic 2D sim in examples/lab-simulation. Nothing in the repo requires it by default.
---

# MuJoCo backend (optional install)

**Default (no install):** `examples/lab-simulation` runs a deterministic
stdlib 2D pipette sim with sealed scoring — conformance green without any
physics package. MuJoCo is the upgrade path when the twin needs rigid-body
contact, arm kinematics, or liquid/powder dynamics.

## When to install

When a task pack needs physics MuJoCo models (MJCF workcell, arm + gripper,
powder pour) scored by a sealed evaluator rolling the sim internally.

## Install (user-managed environment, never into the repo)

```bash
python3 -m venv /tmp/opencode/sim-venv
/tmp/opencode/sim-venv/bin/pip install mujoco   # Apache-2.0; wheel is tens of MB, CPU-only fine
```

## Verify (hello-world rollout)

```bash
/tmp/opencode/sim-venv/bin/python - <<'PY'
import mujoco
model = mujoco.MjModel.from_xml_string(
    '<mujoco><worldbody><geom name="floor" type="plane" size="5 5 0.1"/>'
    '<body><freejoint/><geom type="sphere" size="0.2" pos="0 0 1"/></body></worldbody></mujoco>')
data = mujoco.MjData(model)
for _ in range(100):
    mujoco.mj_step(model, data)
print("ball z after 100 steps:", round(float(data.qpos[2]), 3))  # expect near 0.2 (resting)
PY
```

## Rules

- Evaluator stays sealed: programs receive task files only; the sim runs
  inside `evaluate.py` (or a locked backend module), never in program code.
- Record seed + model XML hash with every score; physics must be
  deterministic for a given seed (fixed timestep, no wall-clock seeds).
- Rollback: `rm -rf /tmp/opencode/sim-venv` (owner decision).
