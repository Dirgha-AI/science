"""OpenMM adapter: wrong input, absent backend, and a faked boundary.

No OpenMM is installed or imported here. The present path uses fake
``openmm`` / ``openmm.app`` / ``openmm.unit`` modules planted in
``sys.modules``, so the adapter's translation of an experiment into engine
calls and a ``CloudRun`` is exercised without the engine. The real OpenMM call
path itself was not executed.
"""

from __future__ import annotations

import importlib.util
import sys
import types

import pytest

from dirgha_science.labs import openmm_backend as backend
from dirgha_science.labs.openmm_backend import (
    BackendUnavailable,
    OpenMMBackend,
    available,
)

PDB = (
    "ATOM      1  N   MET A   1       0.000   0.000   0.000  1.00  0.00           N\n"
    "ATOM      2  CA  MET A   1       1.458   0.000   0.000  1.00  0.00           C\n"
    "END\n"
)


def _patch_find_spec(monkeypatch: pytest.MonkeyPatch, present: set[str]) -> None:
    def fake_find_spec(name, package=None):  # noqa: ANN001 - test double
        return object() if name in present else None

    monkeypatch.setattr(importlib.util, "find_spec", fake_find_spec)


class _Quantity:
    """Minimal stand-in for an OpenMM quantity (value + unit product)."""

    def __init__(self, value: float = 1.0) -> None:
        self.value = value

    def __mul__(self, other):  # noqa: D105 - sentinel arithmetic
        return self

    __rmul__ = __mul__

    def __truediv__(self, other):  # noqa: D105
        return self

    __rtruediv__ = __mul__

    def value_in_unit(self, unit):  # noqa: N802, ANN001 - mirrors OpenMM
        return self.value


def _fake_openmm(monkeypatch: pytest.MonkeyPatch, *, potential: float = -1234.5):
    calls: dict[str, object] = {}

    openmm = types.ModuleType("openmm")
    app = types.ModuleType("openmm.app")
    unit = types.ModuleType("openmm.unit")
    for name in ("kelvin", "picosecond", "femtosecond", "kilojoule_per_mole"):
        setattr(unit, name, _Quantity())

    class _Integrator:
        def __init__(self, temperature, friction, timestep):
            calls["integrator"] = (temperature, friction, timestep)

    class _Platform:
        @staticmethod
        def getPlatformByName(name):  # noqa: N802 - mirrors OpenMM
            calls["platform"] = name
            return f"platform:{name}"

    class _ForceField:
        def __init__(self, *names):
            calls["forcefield"] = names

        def createSystem(self, topology):  # noqa: N802 - mirrors OpenMM
            calls["topology"] = topology
            return "system"

    class _PDBFile:
        def __init__(self, handle):
            calls["pdb_text"] = handle.read()
            self.topology = "topology"
            self.positions = "positions"

    class _State:
        def getPotentialEnergy(self):  # noqa: N802 - mirrors OpenMM
            return _Quantity(potential)

    class _Context:
        def __init__(self) -> None:
            self.positions = None

        def setPositions(self, positions):  # noqa: N802 - mirrors OpenMM
            self.positions = positions

        def getState(self, getEnergy=False):  # noqa: N802 - mirrors OpenMM
            calls["get_energy"] = getEnergy
            return _State()

    class _Simulation:
        def __init__(self, topology, system, integrator, platform):
            calls["simulation"] = (topology, system, type(integrator).__name__, platform)
            self.context = _Context()

        def minimizeEnergy(self):  # noqa: N802 - mirrors OpenMM
            calls["minimized"] = True

        def step(self, steps):
            calls["stepped"] = steps

    openmm.LangevinMiddleIntegrator = _Integrator
    openmm.Platform = _Platform
    openmm.unit = unit
    app.ForceField = _ForceField
    app.PDBFile = _PDBFile
    app.Simulation = _Simulation
    for name, module in {"openmm": openmm, "openmm.app": app, "openmm.unit": unit}.items():
        monkeypatch.setitem(sys.modules, name, module)
    _patch_find_spec(monkeypatch, present={"openmm"})
    return calls


# ---------------------------------------------------------------------------
# Wrong input
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "experiment, message",
    [
        (None, "experiment must be a mapping"),
        ({}, "pdb"),
        ({"pdb": ""}, "pdb"),
        ({"pdb": "REMARK nothing to simulate"}, "ATOM"),
        ({"pdb": PDB, "forcefield": []}, "forcefield"),
        ({"pdb": PDB, "forcefield": [""]}, "forcefield[0]"),
        ({"pdb": PDB, "steps": -1}, "steps"),
        ({"pdb": PDB, "steps": 1.5}, "steps"),
        ({"pdb": PDB, "minimize": "yes"}, "minimize"),
        ({"pdb": PDB, "temperature_kelvin": 0}, "temperature_kelvin"),
        ({"pdb": PDB, "timestep_fs": "2"}, "timestep_fs"),
    ],
)
def test_wrong_input_fails_without_the_library(
    monkeypatch: pytest.MonkeyPatch, experiment, message: str
) -> None:
    _patch_find_spec(monkeypatch, present=set())
    with pytest.raises(ValueError) as excinfo:
        OpenMMBackend().submit(experiment)
    assert message in str(excinfo.value)


def test_absent_backend_refuses_by_name(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_find_spec(monkeypatch, present=set())
    assert available() is False
    with pytest.raises(BackendUnavailable) as excinfo:
        OpenMMBackend().submit({"pdb": PDB})
    assert "openmm backend unavailable" in str(excinfo.value)
    assert "refusing to fabricate an energy" in str(excinfo.value)
    assert backend.OpenMMBackendUnavailable is BackendUnavailable


# ---------------------------------------------------------------------------
# Present path, faked at the import boundary
# ---------------------------------------------------------------------------


def test_minimised_run_returns_potential_energy(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _fake_openmm(monkeypatch, potential=-1234.5)
    run = OpenMMBackend().submit({"pdb": PDB})
    assert run.status == "completed"
    assert run.outputs["value"] == pytest.approx(-1234.5)
    assert run.outputs["unit"] == "kilojoule_per_mole"
    assert run.outputs["potential_energy_kj_mol"] == pytest.approx(-1234.5)
    assert run.outputs["minimized"] is True
    assert run.outputs["steps_completed"] == 0
    assert run.outputs["platform"] == "Reference"
    assert run.outputs["forcefield"] == ["amber14-all.xml", "amber14/tip3p.xml"]
    assert run.run_ref.startswith("openmm-")
    assert calls["minimized"] is True
    assert "stepped" not in calls
    assert calls["platform"] == "Reference"
    assert calls["forcefield"] == ("amber14-all.xml", "amber14/tip3p.xml")
    assert calls["pdb_text"] == PDB
    assert calls["get_energy"] is True


def test_steps_and_custom_forcefield_reach_the_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _fake_openmm(monkeypatch)
    run = OpenMMBackend().submit(
        {
            "pdb": PDB,
            "forcefield": "charmm36.xml",
            "minimize": False,
            "steps": 50,
            "temperature_kelvin": 310.0,
        }
    )
    assert run.outputs["steps_completed"] == 50
    assert run.outputs["minimized"] is False
    assert run.outputs["forcefield"] == ["charmm36.xml"]
    assert run.outputs["temperature_kelvin"] == pytest.approx(310.0)
    assert calls["stepped"] == 50
    assert "minimized" not in calls
    assert calls["forcefield"] == ("charmm36.xml",)


def test_run_ref_is_deterministic(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_openmm(monkeypatch)
    assert OpenMMBackend().submit({"pdb": PDB}).run_ref == OpenMMBackend().submit({"pdb": PDB}).run_ref


def test_backend_satisfies_the_cloud_lab_shape() -> None:
    lab = OpenMMBackend()
    assert lab.name == "openmm"
    assert callable(lab.submit)
