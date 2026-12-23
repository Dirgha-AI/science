"""Materials Project adapter: wrong input, missing key, absent client, faked query.

The hosted API is never called here: the key path is exercised with
``monkeypatch.setenv`` and the query path with a fake ``mp_api.client`` module
in ``sys.modules``. That is the boundary this adapter owns, so the tests prove
the adapter's own logic; the real hosted query was not executed.
"""

from __future__ import annotations

import importlib.util
import os
import sys
import types

import pytest

from dirgha_science.labs import materials_project as backend
from dirgha_science.labs.materials_project import (
    API_KEY_ENV,
    BackendUnavailable,
    MaterialsProjectBackend,
    MaterialsProjectKeyMissing,
    available,
    credentialed,
)


def _patch_find_spec(monkeypatch: pytest.MonkeyPatch, present: set[str]) -> None:
    def fake_find_spec(name, package=None):  # noqa: ANN001 - test double
        return object() if name in present else None

    monkeypatch.setattr(importlib.util, "find_spec", fake_find_spec)


class _Doc:
    def __init__(self, **kwargs) -> None:
        for key, value in kwargs.items():
            setattr(self, key, value)


def _fake_client(monkeypatch: pytest.MonkeyPatch, documents):
    calls: dict[str, object] = {}

    class _Summary:
        @staticmethod
        def search(**kwargs):
            calls["search"] = kwargs
            return documents

    class _Materials:
        summary = _Summary()

    class _Rester:
        def __init__(self, api_key=None, **kwargs):
            calls["api_key"] = api_key or os.environ.get(API_KEY_ENV)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        materials = _Materials()

    client = types.ModuleType("mp_api.client")
    client.MPRester = _Rester
    monkeypatch.setitem(sys.modules, "mp_api", types.ModuleType("mp_api"))
    monkeypatch.setitem(sys.modules, "mp_api.client", client)
    _patch_find_spec(monkeypatch, present={"mp_api"})
    return calls


SILICON = _Doc(
    material_id="mp-149",
    formula_pretty="Si",
    energy_above_hull=0.0,
    formation_energy_per_atom=-0.62,
    band_gap=0.61,
    is_stable=True,
    nsites=2,
)


# ---------------------------------------------------------------------------
# Wrong input
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "experiment, message",
    [
        (None, "experiment must be a mapping"),
        ({}, "material_id or formula is required"),
        ({"material_id": "  "}, "material_id or formula is required"),
        ({"formula": 1}, "material_id or formula is required"),
        ({"material_id": "mp-149", "formula": "Si"}, "not both"),
    ],
)
def test_wrong_input_fails_before_credentials(
    monkeypatch: pytest.MonkeyPatch, experiment, message: str
) -> None:
    monkeypatch.delenv(API_KEY_ENV, raising=False)
    _patch_find_spec(monkeypatch, present=set())
    with pytest.raises(ValueError) as excinfo:
        MaterialsProjectBackend().submit(experiment)
    assert message in str(excinfo.value)


# ---------------------------------------------------------------------------
# The key gate: a named refusal, never a pretend answer
# ---------------------------------------------------------------------------


def test_missing_key_refuses_by_name_and_queries_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(API_KEY_ENV, raising=False)
    monkeypatch.setattr(importlib.util, "find_spec", lambda name, package=None: None)

    def _explode(*args, **kwargs):  # pragma: no cover - must never run
        raise AssertionError("no client import may happen without a key")

    monkeypatch.setattr(backend, "_import", _explode)

    assert credentialed() is False
    with pytest.raises(MaterialsProjectKeyMissing) as excinfo:
        MaterialsProjectBackend().submit({"material_id": "mp-149"})
    message = str(excinfo.value)
    assert "missing_credentials" in message
    assert API_KEY_ENV in message
    assert "no query was attempted" in message
    assert isinstance(excinfo.value, BackendUnavailable)


def test_key_present_but_client_absent_refuses_by_name(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(API_KEY_ENV, "test-key-not-a-secret")
    _patch_find_spec(monkeypatch, present=set())
    assert available() is False
    with pytest.raises(BackendUnavailable) as excinfo:
        MaterialsProjectBackend().submit({"material_id": "mp-149"})
    assert "materials-project backend unavailable" in str(excinfo.value)
    assert "refusing to fabricate a material" in str(excinfo.value)
    assert not isinstance(excinfo.value, MaterialsProjectKeyMissing)


def test_key_can_come_from_the_environment_or_the_constructor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(API_KEY_ENV, "env-key")
    calls = _fake_client(monkeypatch, [_Doc(**vars(SILICON))])
    MaterialsProjectBackend().submit({"material_id": "mp-149"})
    assert calls["api_key"] == "env-key"

    calls = _fake_client(monkeypatch, [_Doc(**vars(SILICON))])
    MaterialsProjectBackend(api_key="explicit-key").submit({"material_id": "mp-149"})
    assert calls["api_key"] == "explicit-key"


# ---------------------------------------------------------------------------
# Query path, faked at the client boundary
# ---------------------------------------------------------------------------


def test_completed_lookup_returns_summary(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(API_KEY_ENV, "k")
    calls = _fake_client(monkeypatch, [_Doc(**vars(SILICON))])
    run = MaterialsProjectBackend().submit({"material_id": "mp-149"})

    assert run.status == "completed"
    assert run.outputs["value"] == pytest.approx(0.0)
    assert run.outputs["unit"] == "eV_per_atom"
    assert run.outputs["energy_above_hull_eV"] == pytest.approx(0.0)
    assert run.outputs["material_id"] == "mp-149"
    assert run.outputs["formula"] == "Si"
    assert run.outputs["is_stable"] is True
    assert run.outputs["band_gap_eV"] == pytest.approx(0.61)
    assert run.outputs["n_matches"] == 1
    assert run.run_ref.startswith("materials-project-")
    assert calls["search"]["material_ids"] == ["mp-149"]


def test_formula_query_maps_to_the_formula_selector(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(API_KEY_ENV, "k")
    calls = _fake_client(monkeypatch, [_Doc(**vars(SILICON))])
    run = MaterialsProjectBackend().submit({"formula": "SiO2"})
    assert run.status == "completed"
    assert calls["search"]["formula"] == "SiO2"
    assert "material_ids" not in calls["search"]


def test_no_match_is_a_named_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(API_KEY_ENV, "k")
    _fake_client(monkeypatch, [])
    run = MaterialsProjectBackend().submit({"material_id": "mp-999999999"})
    assert run.status == "failed"
    assert run.outputs["reason"] == "not_found"
    assert "value" not in run.outputs


def test_unavailable_hull_energy_is_not_filled_in(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(API_KEY_ENV, "k")
    document = _Doc(**{**vars(SILICON), "energy_above_hull": None})
    _fake_client(monkeypatch, [document])
    run = MaterialsProjectBackend().submit({"material_id": "mp-149"})
    assert run.status == "failed"
    assert run.outputs["reason"] == "energy_above_hull_unavailable"
    assert run.outputs["material_id"] == "mp-149"
    assert "value" not in run.outputs


def test_mappings_are_accepted_as_documents(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(API_KEY_ENV, "k")
    _fake_client(monkeypatch, [vars(SILICON)])
    run = MaterialsProjectBackend().submit({"material_id": "mp-149"})
    assert run.status == "completed"
    assert run.outputs["material_id"] == "mp-149"


def test_backend_satisfies_the_cloud_lab_shape() -> None:
    lab = MaterialsProjectBackend()
    assert lab.name == "materials-project"
    assert callable(lab.submit)
