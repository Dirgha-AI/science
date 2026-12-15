---
name: rdkit
description: Install and verify the optional RDKit backend for molecule validation/fingerprints. Use only when a workload needs real chemical validity or Morgan fingerprints beyond the fake backend. FakeBackend is the default.
---

# RDKit backend (optional install)

**Default (no install):** `dirgha_science.labs.molecules.FakeBackend` —
documented-as-fake SMILES sanity rules + hash fingerprints, deterministic
ranking. `RdkitBackend` raises a named `ImportError` when RDKit is absent;
importing the module never requires it.

## When to install

When molecule candidates need real valence/aromaticity validation or
Morgan fingerprints (e.g. before any docking/MD spend).

## Install (user-managed environment, never into the repo)

```bash
python3 -m venv /tmp/opencode/medical-venv
/tmp/opencode/medical-venv/bin/pip install rdkit   # BSD-3-Clause
```

## Verify

```bash
PYTHONPATH=/root/dirgha-science-work /tmp/opencode/medical-venv/bin/python -c "
from dirgha_science.labs.molecules import RdkitBackend
b = RdkitBackend()
print(b.validate('c1ccccc1'), len(b.fingerprints('c1ccccc1')))"
PYTHONPATH=/root/dirgha-science-work python3 -m pytest tests/labs/test_molecules.py -q   # rdkit test un-skips when present
```

## Rules

- FakeBackend rankings must never be quoted as chemical evidence; label
  `backend=fake` in any output. Rollback: remove the disposable venv
  (owner decision; data-loss gate if it holds anything else).
