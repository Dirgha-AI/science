"""Materials Project adapter behind the ``CloudLab`` protocol, key-gated.

The Materials Project is a hosted database, not an engine: this adapter
submits a lookup (``name`` plus ``submit(experiment) -> CloudRun``) exactly
like the PySCF and OpenMM adapters, so a campaign or run can query it through
the same seam.

Experiment shape (``material_id`` or ``formula``, exactly one)::

    {"material_id": "mp-149"}
    {"formula": "SiO2"}

``outputs`` carries the material's identity and its summary numbers plus the
campaign pair ``value`` / ``unit`` -- ``value`` is the energy above hull in
eV/atom, negative values meaning thermodynamically stable.

Honesty contract:

* Input is validated first (``ValueError`` naming the field), then the key is
  checked, then the client is imported. A missing key raises
  :class:`MaterialsProjectKeyMissing` -- a named refusal, never a cached,
  guessed or empty-but-successful answer.
* A missing ``mp_api`` client raises :class:`BackendUnavailable` with a named
  reason.
* A query with no match returns ``status="failed"`` and
  ``reason="not_found"``; a material whose energy above hull is not tabulated
  returns ``status="failed"`` with ``reason="energy_above_hull_unavailable"``
  and the identity it did find. Nothing is filled in from a different field.
* Nothing third-party is imported at module load; ``available()`` uses
  ``importlib.util.find_spec`` and the client import happens inside
  ``submit``.

No query is attempted in the test suite: the boundary is faked with a fake
``mp_api.client`` module in ``sys.modules`` (see
``tests/labs/test_materials_project.py``), so the hosted path itself was not
executed here.
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.metadata
import importlib.util
import json
import os
from typing import Any, Mapping

from .cloudlab import CloudRun

__all__ = [
    "API_KEY_ENV",
    "BackendUnavailable",
    "MaterialsProjectBackend",
    "MaterialsProjectBackendUnavailable",
    "MaterialsProjectKeyMissing",
    "available",
    "credentialed",
]

_INSTALL_HINT = "pip install mp-api"
_BACKEND = "mp_api"
API_KEY_ENV = "MP_API_KEY"
_FIELDS = (
    "material_id",
    "formula_pretty",
    "energy_above_hull",
    "formation_energy_per_atom",
    "band_gap",
    "is_stable",
    "nsites",
)


class BackendUnavailable(RuntimeError):
    """Raised when the ``mp_api`` client is not installed."""


# Alias for callers that prefer the longer, backend-specific name.
MaterialsProjectBackendUnavailable = BackendUnavailable


class MaterialsProjectKeyMissing(BackendUnavailable):
    """Raised when ``MP_API_KEY`` is absent; no query is attempted."""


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
    """True iff the ``mp_api`` client is discoverable (no import performed)."""

    return _spec_available(_BACKEND)


def credentialed() -> bool:
    """True iff a Materials Project key is present in the environment."""

    return bool((os.environ.get(API_KEY_ENV) or "").strip())


def _hash(payload: Any) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode()
    ).hexdigest()


def _version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except Exception:  # metadata absent (source checkout, fake module)
        return "unknown"


def _validate(experiment: Any) -> dict[str, Any]:
    """Normalise a lookup dict; ``ValueError`` unless exactly one key is given."""

    if not isinstance(experiment, Mapping):
        raise ValueError(f"experiment must be a mapping, got {type(experiment).__name__}")
    material_id = experiment.get("material_id")
    formula = experiment.get("formula")
    has_id = isinstance(material_id, str) and bool(material_id.strip())
    has_formula = isinstance(formula, str) and bool(formula.strip())
    if has_id and has_formula:
        raise ValueError("experiment: give either material_id or formula, not both")
    if not has_id and not has_formula:
        raise ValueError("experiment: material_id or formula is required")
    if has_id:
        return {"material_id": material_id.strip()}
    return {"formula": formula.strip()}


def _field(document: Any, name: str) -> Any:
    """Read ``name`` off an mp-api summary document (object or mapping)."""

    if isinstance(document, Mapping):
        return document.get(name)
    return getattr(document, name, None)


def _import(name: str):
    """Lazy import seam: tests plant a fake module under this name."""

    return importlib.import_module(name)


class MaterialsProjectBackend:
    """Query the hosted Materials Project summary endpoint by id or formula."""

    name = "materials-project"

    def __init__(self, api_key: str | None = None) -> None:
        self._api_key = api_key

    def _key(self) -> str:
        key = self._api_key or os.environ.get(API_KEY_ENV) or ""
        if not key.strip():
            raise MaterialsProjectKeyMissing(
                f"missing_credentials: {API_KEY_ENV} is not set for provider "
                f"{self.name}; set it to query the hosted Materials Project API "
                "(no query was attempted)"
            )
        return key.strip()

    def _query(self, key: str, request: dict[str, Any]) -> list[Any]:
        client = _import("mp_api.client")
        rester_class = getattr(client, "MPRester", None)
        if rester_class is None:
            raise BackendUnavailable(
                f"materials-project backend unavailable: 'mp_api.client' has no MPRester "
                f"(install a supported client, e.g. `{_INSTALL_HINT}`); refusing to fabricate a material"
            )
        with rester_class(key) as rester:
            summary = getattr(rester, "materials").summary
            if "material_id" in request:
                documents = summary.search(material_ids=[request["material_id"]], fields=list(_FIELDS))
            else:
                documents = summary.search(formula=request["formula"], fields=list(_FIELDS))
        return list(documents or [])

    def submit(self, experiment: dict[str, Any]) -> CloudRun:
        """Look one material up; ``CloudRun`` with its summary or a named failure."""

        request = _validate(experiment)
        key = self._key()
        if not available():
            raise BackendUnavailable(
                f"materials-project backend unavailable: '{_BACKEND}' not found "
                f"(install it, e.g. `{_INSTALL_HINT}`); refusing to fabricate a material"
            )

        documents = self._query(key, request)
        if not documents:
            outputs = {
                "reason": "not_found",
                "query": dict(request),
                "unit": "eV_per_atom",
                "client": _version(_BACKEND),
            }
            return CloudRun(
                run_ref="materials-project-" + _hash({"experiment": request, "outputs": outputs})[:12],
                status="failed",
                outputs=outputs,
            )

        document = documents[0]
        energy = _field(document, "energy_above_hull")
        outputs = {
            "material_id": _field(document, "material_id"),
            "formula": _field(document, "formula_pretty"),
            "unit": "eV_per_atom",
            "is_stable": _field(document, "is_stable"),
            "nsites": _field(document, "nsites"),
            "band_gap_eV": _field(document, "band_gap"),
            "formation_energy_per_atom_eV": _field(document, "formation_energy_per_atom"),
            "n_matches": len(documents),
            "client": _version(_BACKEND),
        }
        if energy is None:
            outputs["reason"] = "energy_above_hull_unavailable"
            return CloudRun(
                run_ref="materials-project-" + _hash({"experiment": request, "outputs": outputs})[:12],
                status="failed",
                outputs=outputs,
            )
        outputs["value"] = float(energy)
        outputs["energy_above_hull_eV"] = float(energy)
        return CloudRun(
            run_ref="materials-project-" + _hash({"experiment": request, "outputs": outputs})[:12],
            status="completed",
            outputs=outputs,
        )
