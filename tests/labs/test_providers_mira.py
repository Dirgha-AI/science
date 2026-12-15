"""Mira provider: process boundary, fail-closed without a user-installed binary.

No Mira code is imported or vendored (GPL-3.0 vs Apache-2.0); tests use
monkeypatched subprocess/shutil only.
"""

from __future__ import annotations

import hashlib

import dirgha_science.labs.providers_mira as pm
from dirgha_science.labs.contracts import DataClass, JobSpec
from dirgha_science.labs.providers import PlacementDenied


def _spec(**overrides) -> JobSpec:
    base = dict(
        job_id="j1",
        tool="mira:radiomics",
        image_digest="sha256:external",
        inputs=["scan.nii.gz"],
        data_class=DataClass.CLINICAL,
        timeout_seconds=60,
    )
    base.update(overrides)
    return JobSpec(**base)


def test_missing_binary_denies_named(monkeypatch) -> None:
    monkeypatch.setattr(pm.shutil, "which", lambda _: None)
    monkeypatch.delenv("MIRA_BIN", raising=False)
    provider = pm.MiraProvider()
    try:
        provider.run(_spec())
        raised = ""
    except PlacementDenied as exc:
        raised = str(exc)
    assert raised.startswith("missing_mira_binary")


def test_command_construction_is_exact() -> None:
    provider = pm.MiraProvider()
    cmd = provider.build_command("/usr/bin/mira", _spec())
    assert cmd == ["/usr/bin/mira", "run", "--skill", "radiomics", "scan.nii.gz"]


def test_run_hashes_stdout_and_records_exit(monkeypatch) -> None:
    monkeypatch.setattr(pm.shutil, "which", lambda _: "/usr/bin/mira")

    class Proc:
        returncode = 0
        stdout = b"radiomics done\n"
        stderr = b""

    seen = {}

    def fake_run(cmd, **kwargs):
        seen["cmd"] = cmd
        seen["timeout"] = kwargs.get("timeout")
        return Proc()

    monkeypatch.setattr(pm.subprocess, "run", fake_run)
    result = pm.MiraProvider().run(_spec())
    assert result.provider == "mira"
    assert result.exit_code == 0
    assert result.stdout_sha256 == hashlib.sha256(b"radiomics done\n").hexdigest()
    assert seen["timeout"] == 60


def test_clinical_class_allowed_locally_by_policy() -> None:
    from dirgha_science.labs.policy import decide

    decision = decide(provider="mira", data_class="clinical")
    assert decision.allowed is True
    assert decide(provider="mira", data_class="bogus").reason_code == "unknown_data_class"
