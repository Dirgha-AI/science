---
name: radiomics
description: Install and verify the optional PyRadiomics backend for full IBSI radiomics features. Use only when a workload needs standardized radiomics beyond radiomics-lite. The lite numpy implementation is the default.
---

# Radiomics backend (optional install)

**Default (no install):** `dirgha_science.labs.radiomics_lite.extract_features`
— clean-room shape/first-order/GLCM-lite over numpy, deterministic, tested.
`dirgha_science.labs.radiomics_backend` fails closed (`BackendUnavailable`)
when PyRadiomics is absent; it never fabricates values.

## When to install

When a study needs IBSI-standardized features or exact PyRadiomics parity
spot-checks against the lite implementation.

## Install (user-managed environment, never into the repo)

```bash
python3 -m venv /tmp/opencode/medical-venv
/tmp/opencode/medical-venv/bin/pip install pyradiomics SimpleITK   # BSD-3-Clause + Apache-2.0
```

## Verify

```bash
PYTHONPATH=/root/dirgha-science-work /tmp/opencode/medical-venv/bin/python -c "
from dirgha_science.labs.radiomics_backend import available, extract_features_full
print('available:', available())"
PYTHONPATH=/root/dirgha-science-work python3 -m pytest tests/labs/test_radiomics_backend.py tests/labs/test_radiomics_lite.py -q
```

## Rules

- Compare lite vs full with `compare_features` on a synthetic fixture and
record deltas in the audit note before quoting either set.
- Rollback: `rm -rf /tmp/opencode/medical-venv` with owner decision.
