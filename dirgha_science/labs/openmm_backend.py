"""OpenMM molecular-dynamics adapter behind the ``CloudLab`` protocol.

The same campaign seam as :class:`dirgha_science.labs.pyscf_backend.PySCFBackend`:
``name`` plus ``submit(experiment) -> CloudRun``, so ``cloud_instrument`` wires an
OpenMM box into a campaign with no new call path.

Experiment shape (``pdb`` required, a PDB file's *text*)::

    {"pdb": "ATOM      1  N   MET A   1 ...\\n",
     "forcefield": ["amber14-all.xml", "amber14/tip3p.xml"],
     "temperature_kelvin": 300.0, "friction_per_ps": 1.0, "timestep_fs": 2.0,
     "minimize": true, "steps": 0}

``outputs`` carries the engine's numbers plus the campaign pair ``value`` /
``unit`` (potential energy in kJ/mol).

Honesty contract:

* Input is validated before anything else: a malformed experiment raises
  ``ValueError`` naming the field, with or without OpenMM installed.
* Absent OpenMM raises :class:`BackendUnavailable` with a named reason; no
  energy, trajectory or force field is invented.
* Simulations run on the deterministic ``Reference`` platform with
  ``NoCutoff`` and no GPU, because an adapter that silently picks a GPU
  kernel is not reproducible. The platform is echoed in ``outputs``.
* Nothing third-party is imported at module load; ``available()`` uses
  ``importlib.util.find_spec`` and imports happen inside ``submit``.

Tests exercise the boundary with fake ``openmm`` / ``openmm.app`` /
``openmm.unit`` modules in ``sys.modules`` (see
``tests/labs/test_openmm_backend.py``); the real library path is not executed
on a host without OpenMM.
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.metadata
import importlib.util
import json
from typing import Any, Mapping

from .cloudlab import CloudRun

__all__ = [
    "BackendUnavailable",
    "DEFAULT_FORCEFIELD",
    "OpenMMBackend",
    "OpenMMBackendUnavailable",
    "available",
]

_INSTALL_HINT = "pip install openmm"
_BACKEND = "openmm"
DEFAULT_FORCEFIELD = ("amber14-all.xml", "amber14/tip3p.xml")
_PLATFORM = "Reference"


class BackendUnavailable(RuntimeError):
    """Raised when OpenMM is not installed; no energy is ever fabricated."""


# Alias for callers that prefer the longer, backend-specific name.
OpenMMBackendUnavailable = BackendUnavailable


def _spec_available(name: str) -> bool:
    """True iff ``importlib.util.find_spec(name)`` finds a spec.

    Called through the ``importlib.util`` module attribute so tests can
    monkeypatch it deterministically.
    """

    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ModuleNotFoundError, ValueError, AttributeError):
        return False


def available() -> bool:
    """True iff ``openmm`` is discoverable (no import performed)."""

    return _spec_available(_BACKEND)


def _hash(payload: Any) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


def _version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except Exception:  # metadata absent (source checkout, fake module)
        return "unknown"


def _require_number(experiment: Mapping[str, Any], key: str, default: float) -> float:
    value = experiment.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{key} must be a number, got {value!r}")
    if not float(value) > 0:
        raise ValueError(f"{key} must be > 0, got {value!r}")
    return float(value)


def _require_steps(experiment: Mapping[str, Any]) -> int:
    value = experiment.get("steps", 0)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"steps must be an integer, got {value!r}")
    if value < 0:
        raise ValueError(f"steps must be >= 0, got {value!r}")
    return value


def _validate(experiment: Any) -> dict[str, Any]:
    """Normalise an experiment dict; ``ValueError`` on anything unusable."""

    if not isinstance(experiment, Mapping):
        raise ValueError(f"experiment must be a mapping, got {type(experiment).__name__}")

    pdb = experiment.get("pdb")
    if not isinstance(pdb, str) or not pdb.strip():
        raise ValueError("pdb: a non-empty PDB file's text is required")
    if "ATOM" not in pdb and "HETATM" not in pdb:
        raise ValueError("pdb: text has no ATOM or HETATM record, so there is nothing to simulate")

    forcefield = experiment.get("forcefield", DEFAULT_FORCEFIELD)
    if isinstance(forcefield, str):
        forcefield = [forcefield]
    if not isinstance(forcefield, (list, tuple)) or not forcefield:
        raise ValueError(f"forcefield must be a non-empty list of XML names, got {forcefield!r}")
    names: list[str] = []
    for index, entry in enumerate(forcefield):
        if not isinstance(entry, str) or not entry.strip():
            raise ValueError(f"forcefield[{index}] must be a non-empty string, got {entry!r}")
        names.append(entry.strip())

    minimize = experiment.get("minimize", True)
    if not isinstance(minimize, bool):
        raise ValueError(f"minimize must be a boolean, got {minimize!r}")

    return {
        "pdb": pdb,
        "forcefield": names,
        "temperature_kelvin": _require_number(experiment, "temperature_kelvin", 300.0),
        "friction_per_ps": _require_number(experiment, "friction_per_ps", 1.0),
        "timestep_fs": _require_number(experiment, "timestep_fs", 2.0),
        "minimize": minimize,
        "steps": _require_steps(experiment),
    }


def _import(name: str):
    """Lazy import seam: tests plant a fake module under this name."""

    return importlib.import_module(name)


class OpenMMBackend:
    """Minimise (and optionally integrate) a PDB system in OpenMM."""

    name = "openmm"

    def __init__(self, *, platform: str = _PLATFORM) -> None:
        if not isinstance(platform, str) or not platform.strip():
            raise ValueError(f"platform must be a non-empty string, got {platform!r}")
        self.platform = platform.strip()

    def _simulate(self, request: dict[str, Any]) -> dict[str, Any]:
        import io

        openmm = _import("openmm")
        app = _import("openmm.app")
        unit = _import("openmm.unit")

        pdb = app.PDBFile(io.StringIO(request["pdb"]))
        forcefield = app.ForceField(*request["forcefield"])
        system = forcefield.createSystem(pdb.topology)
        integrator = openmm.LangevinMiddleIntegrator(
            request["temperature_kelvin"] * unit.kelvin,
            request["friction_per_ps"] / unit.picosecond,
            request["timestep_fs"] * unit.femtosecond,
        )
        simulation = app.Simulation(
            pdb.topology,
            system,
            integrator,
            openmm.Platform.getPlatformByName(self.platform),
        )
        simulation.context.setPositions(pdb.positions)
        if request["minimize"]:
            simulation.minimizeEnergy()
        if request["steps"]:
            simulation.step(request["steps"])
        state = simulation.context.getState(getEnergy=True)
        potential = state.getPotentialEnergy().value_in_unit(unit.kilojoule_per_mole)
        return {
            "potential_energy_kj_mol": float(potential),
            "steps_completed": request["steps"],
            "minimized": request["minimize"],
        }

    def submit(self, experiment: dict[str, Any]) -> CloudRun:
        """Run one simulation; ``CloudRun`` with the potential energy."""

        request = _validate(experiment)
        if not available():
            raise BackendUnavailable(
                f"openmm backend unavailable: '{_BACKEND}' not found "
                f"(install it, e.g. `{_INSTALL_HINT}`); refusing to fabricate an energy"
            )

        results = self._simulate(request)
        energy = results["potential_energy_kj_mol"]
        outputs = {
            "value": energy,
            "unit": "kilojoule_per_mole",
            "potential_energy_kj_mol": energy,
            "steps_completed": results["steps_completed"],
            "minimized": results["minimized"],
            "platform": self.platform,
            "forcefield": list(request["forcefield"]),
            "temperature_kelvin": request["temperature_kelvin"],
            "openmm": _version(_BACKEND),
        }
        return CloudRun(
            run_ref="openmm-" + _hash({"experiment": request, "outputs": outputs})[:12],
            status="completed",
            outputs=outputs,
        )
