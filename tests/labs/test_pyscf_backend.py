"""PySCF adapter: wrong input, absent backend, and a faked boundary.

The absent path is simulated by monkeypatching ``importlib.util.find_spec``
and the *present* path is simulated with fake ``pyscf`` modules planted in
``sys.modules``: the real library is never imported here, so this file runs on
a host without PySCF. The real PySCF call path itself was not executed.
"""

from __future__ import annotations

import importlib.util
import sys
import types

import pytest

from dirgha_science.labs import pyscf_backend as backend
from dirgha_science.labs.cloudlab import CloudLabUnavailable, cloud_instrument
from dirgha_science.labs.pyscf_backend import (
    BackendUnavailable,
    PySCFBackend,
    available,
)

WATER = [
    ["O", [0.0, 0.0, 0.1173]],
    ["H", [0.0, 0.7572, -0.4692]],
    ["H", [0.0, -0.7572, -0.4692]],
]


def _patch_find_spec(monkeypatch: pytest.MonkeyPatch, present: set[str]) -> None:
    def fake_find_spec(name, package=None):  # noqa: ANN001 - test double
        return object() if name in present else None

    monkeypatch.setattr(importlib.util, "find_spec", fake_find_spec)


def _fake_pyscf(monkeypatch: pytest.MonkeyPatch, *, converged: bool = True, e_tot: float = -75.0):
    """Plant the four modules the adapter imports, recording the calls."""

    calls: dict[str, object] = {}

    class _Mol:
        nelectron = 10
        kwargs: dict[str, object] = {}

    def _M(**kwargs):  # noqa: N802 - mirrors pyscf.gto.M
        calls["mol"] = kwargs
        return _Mol()

    class _MeanField:
        def __init__(self, mol):
            self.mol = mol
            self.converged = converged
            self.e_tot = e_tot
            self.max_cycle = None

        def run(self):
            calls["scf_max_cycle"] = self.max_cycle
            return self

    class _Correlated:
        def __init__(self, mean_field):
            self.mean_field = mean_field
            self.e_corr = -0.2
            self.e_tot = mean_field.e_tot + self.e_corr

        def run(self):
            calls["correlated"] = type(self).__name__
            return self

    modules = {
        "pyscf": types.ModuleType("pyscf"),
        "pyscf.gto": types.ModuleType("pyscf.gto"),
        "pyscf.scf": types.ModuleType("pyscf.scf"),
        "pyscf.mp": types.ModuleType("pyscf.mp"),
        "pyscf.cc": types.ModuleType("pyscf.cc"),
    }
    modules["pyscf.gto"].M = _M
    modules["pyscf.scf"].RHF = _MeanField
    modules["pyscf.scf"].ROHF = _MeanField
    modules["pyscf.scf"].UHF = _MeanField
    modules["pyscf.mp"].MP2 = _Correlated
    modules["pyscf.cc"].CCSD = _Correlated
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)
    _patch_find_spec(monkeypatch, present={"pyscf"})
    return calls


# ---------------------------------------------------------------------------
# Wrong input is a refusal that does not need the library
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "experiment, message",
    [
        (None, "experiment must be a mapping"),
        ({}, "atoms"),
        ({"atoms": []}, "atoms"),
        ({"atoms": [["O"]]}, "atoms[0]"),
        ({"atoms": [["", [0.0, 0.0, 0.0]]]}, "atoms[0]"),
        ({"atoms": [["O", [0.0, 0.0]]]}, "atoms[0]"),
        ({"atoms": [["O", ["x", 0.0, 0.0]]]}, "atoms[0]"),
        ({"atoms": WATER, "basis": ""}, "basis"),
        ({"atoms": WATER, "method": "dft"}, "method"),
        ({"atoms": WATER, "charge": "0"}, "charge"),
        ({"atoms": WATER, "spin": -1}, "spin"),
        ({"atoms": WATER, "max_cycle": 0}, "max_cycle"),
    ],
)
def test_wrong_input_fails_without_the_library(
    monkeypatch: pytest.MonkeyPatch, experiment, message: str
) -> None:
    _patch_find_spec(monkeypatch, present=set())
    with pytest.raises(ValueError) as excinfo:
        PySCFBackend().submit(experiment)
    assert message in str(excinfo.value)


def test_absent_backend_refuses_by_name(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_find_spec(monkeypatch, present=set())
    assert available() is False
    with pytest.raises(BackendUnavailable) as excinfo:
        PySCFBackend().submit({"atoms": WATER})
    message = str(excinfo.value)
    assert "pyscf backend unavailable" in message
    assert "refusing to fabricate an energy" in message
    assert backend.PySCFBackendUnavailable is BackendUnavailable


# ---------------------------------------------------------------------------
# Present path, faked at the import boundary
# ---------------------------------------------------------------------------


def test_completed_run_returns_energy_and_provenance(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _fake_pyscf(monkeypatch, e_tot=-75.0123)
    run = PySCFBackend().submit({"atoms": WATER, "basis": "sto-3g", "method": "ccsd"})
    assert run.status == "completed"
    # The fake's correlated total is the SCF total plus its correlation energy.
    assert run.outputs["value"] == pytest.approx(-75.0123 + -0.2)
    assert run.outputs["unit"] == "hartree"
    assert run.outputs["total_energy_hartree"] == pytest.approx(-75.2123)
    assert run.outputs["method"] == "ccsd"
    assert run.outputs["basis"] == "sto-3g"
    assert run.outputs["n_electrons"] == 10
    assert run.outputs["e_corr_hartree"] == pytest.approx(-0.2)
    assert run.run_ref.startswith("pyscf-")
    assert len(run.run_ref) == len("pyscf-") + 12
    assert calls["correlated"] == "_Correlated"
    assert calls["mol"]["atom"] == [(symbol, tuple(xyz)) for symbol, xyz in WATER]
    assert calls["mol"]["basis"] == "sto-3g"
    assert calls["scf_max_cycle"] == 100


def test_defaults_are_applied(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _fake_pyscf(monkeypatch)
    run = PySCFBackend().submit({"atoms": WATER})
    assert run.outputs["method"] == "rhf"
    assert run.outputs["basis"] == "sto-3g"
    assert calls["mol"]["charge"] == 0
    assert calls["mol"]["spin"] == 0
    assert "e_corr_hartree" not in run.outputs


def test_run_ref_is_deterministic(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_pyscf(monkeypatch)
    first = PySCFBackend().submit({"atoms": WATER})
    second = PySCFBackend().submit({"atoms": WATER})
    assert first.run_ref == second.run_ref


def test_unconverged_scf_is_a_failed_run_not_a_number(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_pyscf(monkeypatch, converged=False)
    run = PySCFBackend().submit({"atoms": WATER})
    assert run.status == "failed"
    assert run.outputs["reason"] == "scf_not_converged"
    assert "value" not in run.outputs
    assert "total_energy_hartree" not in run.outputs


def test_failed_run_raises_through_the_campaign_instrument(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_pyscf(monkeypatch, converged=False)
    instrument = cloud_instrument(PySCFBackend())
    with pytest.raises(CloudLabUnavailable):
        instrument({"atoms": WATER})


def test_campaign_instrument_reads_the_energy(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_pyscf(monkeypatch, e_tot=-76.4)
    measurement = cloud_instrument(PySCFBackend())({"atoms": WATER})
    assert measurement.value == pytest.approx(-76.4)
    assert measurement.unit == "hartree"
    assert len(measurement.raw_sha256) == 64


def test_backend_satisfies_the_cloud_lab_shape() -> None:
    lab = PySCFBackend()
    assert lab.name == "pyscf"
    assert callable(lab.submit)
