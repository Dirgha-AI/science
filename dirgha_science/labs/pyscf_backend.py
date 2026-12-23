"""PySCF quantum-chemistry adapter behind the ``CloudLab`` protocol.

A campaign needs one way to submit a calculation and read a number back, no
matter which engine computes it. :class:`PySCFBackend` is that seam for
PySCF: it implements ``CloudLab`` (``name``, ``submit(experiment) -> CloudRun``
from :mod:`dirgha_science.labs.cloudlab`), so ``cloud_instrument`` accepts it
exactly as it accepts ``FakeCloudLab`` -- no new call path per provider.

Experiment shape (a plain dict, all keys optional except ``atoms``)::

    {"atoms": [["O", [0.0, 0.0, 0.1173]], ["H", [0.0, 0.7572, -0.4692]], ...],
     "basis": "sto-3g", "method": "ccsd", "charge": 0, "spin": 0,
     "max_cycle": 100}

``method`` is one of ``rhf``, ``rohf``, ``uhf``, ``mp2``, ``ccsd``. Coordinates
are Angstrom. ``outputs`` carries the engine's own numbers plus the campaign
pair ``value`` / ``unit`` so a campaign can rank runs without knowing the
engine.

Honesty contract:

* Input is validated before anything else: a malformed experiment raises
  ``ValueError`` naming the field, whether or not PySCF is installed, so a
  wrong-input control never depends on a heavy library.
* Absent PySCF raises :class:`BackendUnavailable` with a named reason. An
  energy is never estimated, cached or substituted.
* An SCF that does not converge comes back as ``status="failed"`` with
  ``reason="scf_not_converged"`` and no energy -- a failed run is a failed
  run, not a number to carry on with.
* Nothing third-party is imported at module load; ``available()`` uses
  ``importlib.util.find_spec`` and the imports happen inside ``submit``.

Tests exercise the boundary with a fake ``pyscf`` planted in ``sys.modules``
(see ``tests/labs/test_pyscf_backend.py``); the real library path is not
executed on a host without PySCF.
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
    "METHODS",
    "PySCFBackend",
    "PySCFBackendUnavailable",
    "available",
]

_INSTALL_HINT = "pip install pyscf"
_BACKEND = "pyscf"
METHODS = ("rhf", "rohf", "uhf", "mp2", "ccsd")
_DEFAULT_ATOM_SYMBOL_ERROR = "atoms entries must be [symbol, [x, y, z]]"


class BackendUnavailable(RuntimeError):
    """Raised when PySCF is not installed; no energy is ever fabricated."""


# Alias for callers that prefer the longer, backend-specific name.
PySCFBackendUnavailable = BackendUnavailable


def _spec_available(name: str) -> bool:
    """True iff ``importlib.util.find_spec(name)`` finds a spec.

    Called through the ``importlib.util`` module attribute (not a binding
    captured at import time) so tests can monkeypatch it deterministically.
    """

    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ModuleNotFoundError, ValueError, AttributeError):
        return False


def available() -> bool:
    """True iff the ``pyscf`` package is discoverable (no import performed)."""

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


def _atom_entry(entry: Any, index: int) -> tuple[str, tuple[float, float, float]]:
    """One ``[symbol, [x, y, z]]`` pair, or ``ValueError`` naming the index."""

    if not isinstance(entry, (list, tuple)) or len(entry) != 2:
        raise ValueError(f"atoms[{index}]: expected [symbol, [x, y, z]], got {entry!r}")
    symbol, coords = entry
    if not isinstance(symbol, str) or not symbol.strip():
        raise ValueError(f"atoms[{index}]: symbol must be a non-empty string, got {symbol!r}")
    if not isinstance(coords, (list, tuple)) or len(coords) != 3:
        raise ValueError(f"atoms[{index}]: coordinates must be [x, y, z], got {coords!r}")
    try:
        xyz = tuple(float(value) for value in coords)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"atoms[{index}]: coordinates must be numbers ({exc})") from exc
    return symbol.strip(), xyz  # type: ignore[return-value]


def _require_int(experiment: Mapping[str, Any], key: str, default: int) -> int:
    value = experiment.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{key} must be an integer, got {value!r}")
    return value


def _validate(experiment: Any) -> dict[str, Any]:
    """Normalise an experiment dict; ``ValueError`` on anything unusable."""

    if not isinstance(experiment, Mapping):
        raise ValueError(f"experiment must be a mapping, got {type(experiment).__name__}")
    atoms = experiment.get("atoms")
    if not isinstance(atoms, (list, tuple)) or not atoms:
        raise ValueError(f"atoms: a non-empty list is required ({_DEFAULT_ATOM_SYMBOL_ERROR})")
    parsed = [_atom_entry(entry, index) for index, entry in enumerate(atoms)]

    basis = experiment.get("basis", "sto-3g")
    if not isinstance(basis, str) or not basis.strip():
        raise ValueError(f"basis must be a non-empty string, got {basis!r}")
    method = experiment.get("method", "rhf")
    if not isinstance(method, str) or method.strip().lower() not in METHODS:
        raise ValueError(f"method must be one of {list(METHODS)}, got {method!r}")
    charge = _require_int(experiment, "charge", 0)
    spin = _require_int(experiment, "spin", 0)
    if spin < 0:
        raise ValueError(f"spin must be >= 0, got {spin!r}")
    max_cycle = _require_int(experiment, "max_cycle", 100)
    if max_cycle < 1:
        raise ValueError(f"max_cycle must be >= 1, got {max_cycle!r}")

    return {
        "atoms": parsed,
        "basis": basis.strip(),
        "method": method.strip().lower(),
        "charge": charge,
        "spin": spin,
        "max_cycle": max_cycle,
    }


def _import(name: str):
    """Lazy import seam: tests plant a fake module under this name."""

    return importlib.import_module(name)


class PySCFBackend:
    """Submit an SCF/MP2/CCSD calculation to PySCF, read Hartree back."""

    name = "pyscf"

    def __init__(self, *, unit: str = "Angstrom") -> None:
        if unit not in ("Angstrom", "Bohr"):
            raise ValueError(f"unit must be 'Angstrom' or 'Bohr', got {unit!r}")
        self.unit = unit

    def _run(self, request: dict[str, Any]) -> dict[str, Any]:
        gto = _import("pyscf.gto")
        scf = _import("pyscf.scf")

        mol = gto.M(
            atom=request["atoms"],
            basis=request["basis"],
            charge=request["charge"],
            spin=request["spin"],
            unit=self.unit,
            verbose=0,
        )
        scf_class = {"rhf": "RHF", "rohf": "ROHF", "uhf": "UHF"}.get(request["method"], "RHF")
        mean_field = getattr(scf, scf_class)(mol)
        mean_field.max_cycle = request["max_cycle"]
        mean_field.run()
        converged = bool(getattr(mean_field, "converged", False))
        energy = getattr(mean_field, "e_tot", None)
        results: dict[str, Any] = {
            "converged": converged,
            "e_scf": None if energy is None else float(energy),
            "n_electrons": int(getattr(mol, "nelectron", 0) or 0),
        }
        if not converged:
            return results

        if request["method"] == "mp2":
            mp = _import("pyscf.mp")
            correlated = mp.MP2(mean_field).run()
            results["e_corr"] = float(getattr(correlated, "e_corr", 0.0))
            results["e_tot"] = float(getattr(correlated, "e_tot"))
        elif request["method"] == "ccsd":
            cc = _import("pyscf.cc")
            correlated = cc.CCSD(mean_field).run()
            results["e_corr"] = float(getattr(correlated, "e_corr", 0.0))
            results["e_tot"] = float(getattr(correlated, "e_tot"))
        else:
            results["e_tot"] = results["e_scf"]
        return results

    def submit(self, experiment: dict[str, Any]) -> CloudRun:
        """Run one calculation; ``CloudRun`` with the energy or a named failure."""

        request = _validate(experiment)
        if not available():
            raise BackendUnavailable(
                f"pyscf backend unavailable: '{_BACKEND}' not found "
                f"(install it, e.g. `{_INSTALL_HINT}`); refusing to fabricate an energy"
            )

        results = self._run(request)
        provenance = {
            "method": request["method"],
            "basis": request["basis"],
            "charge": request["charge"],
            "spin": request["spin"],
            "pyscf": _version(_BACKEND),
        }
        if not results["converged"]:
            outputs: dict[str, Any] = {
                "reason": "scf_not_converged",
                "unit": "hartree",
                **provenance,
                "n_electrons": results["n_electrons"],
                "max_cycle": request["max_cycle"],
            }
            return CloudRun(
                run_ref="pyscf-" + _hash({"experiment": request, "outputs": outputs})[:12],
                status="failed",
                outputs=outputs,
            )

        energy = results["e_tot"]
        outputs = {
            "value": energy,
            "unit": "hartree",
            "total_energy_hartree": energy,
            **provenance,
            "e_scf": results["e_scf"],
            "n_electrons": results["n_electrons"],
        }
        if "e_corr" in results:
            outputs["e_corr_hartree"] = results["e_corr"]
        return CloudRun(
            run_ref="pyscf-" + _hash({"experiment": request, "outputs": outputs})[:12],
            status="completed",
            outputs=outputs,
        )
