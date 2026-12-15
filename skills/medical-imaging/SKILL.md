---
name: medical-imaging
description: Install and verify the optional MONAI/nnU-Net imaging backends for Labs medical-imaging jobs. Use only when a real imaging workload needs DL segmentation/classification beyond the numpy threshold baseline in examples/medical-imaging.
---

# Medical imaging backends (optional install)

**Default (no install):** `examples/medical-imaging` conformance uses a numpy
threshold baseline — Dice 1.0 on the synthetic phantom. DL backends are NOT
required for tests, conformance, or CI.

## When to install

Only when a real workload needs learned segmentation/classification on real
imaging data, and disk headroom is confirmed (`df -h /` ≥ 12G free — torch
wheels are GB-scale).

## Install (user-managed environment, never into the repo)

```bash
python3 -m venv /tmp/opencode/medical-venv   # disposable, outside repo
/tmp/opencode/medical-venv/bin/pip install monai  # Apache-2.0
# nnU-Net alternative (Apache-2.0), pick one, not both by default:
/tmp/opencode/medical-venv/bin/pip install nnunetv2
```

## Verify

```bash
PYTHONPATH=/root/dirgha-science-work /tmp/opencode/medical-venv/bin/python -c "
import importlib.util
print('monai:', importlib.util.find_spec('monai') is not None)
print('nnunetv2:', importlib.util.find_spec('nnunetv2') is not None)"
python3 -m dirgha_science.cli conformance examples/medical-imaging   # baseline still 1.0/0.0
```

## Rules

- Never commit venvs, weights, or checkpoints (gitignored/outside repo).
- Record any production use as a JobSpec with provider `local-process` or
  `self-hosted-k8s` (clinical data never cloud-placed) and a signed receipt.
- Rollback: `rm -rf /tmp/opencode/medical-venv` (own the deletion decision;
  data-loss gate if it holds anything else).
