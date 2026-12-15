---
name: survival
description: Install and verify the optional lifelines backend for Cox PH / AFT survival models. Use only when a workload needs regression models beyond the clean-room Kaplan-Meier estimator. KM lite is the default.
---

# Survival backend (optional install)

**Default (no install):** `dirgha_science.labs.survival.kaplan_meier` —
stdlib product-limit estimator with Greenwood SEs, hand-verified cases.
`survival_backend` fails closed (`BackendUnavailable`) without lifelines.

## When to install

When covariates enter the model (Cox PH), or AFT parametric fits are needed.

## Install (user-managed environment, never into the repo)

```bash
python3 -m venv /tmp/opencode/medical-venv
/tmp/opencode/medical-venv/bin/pip install lifelines pandas   # MIT + BSD-3
```

## Verify

```bash
PYTHONPATH=/root/dirgha-science-work /tmp/opencode/medical-venv/bin/python -c "
from dirgha_science.labs.survival_backend import available, kaplan_meier_lifelines
print('available:', available())
print(kaplan_meier_lifelines([5,6,6,9,10],[1,0,1,1,0]))"   # expect S [0.8,0.6,0.3], median 9.0
PYTHONPATH=/root/dirgha-science-work python3 -m pytest tests/labs/test_survival_backend.py tests/labs/test_survival.py -q
```

## Rules

- KM parity vs clean-room must match on the hand-checked case before any
  Cox result is quoted. Rollback: remove the disposable venv (owner decision).
