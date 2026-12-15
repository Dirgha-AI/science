"""Sandbox providers behind the JobSpec/JobResult contract.

`local-process` is the default provider: it runs the job's tool directly (no
shell), in a fresh temp workdir, with a timeout, and hashes stdout. Cloud
providers land in T06 as fail-closed adapters; the contract does not change.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

from .contracts import JobResult, JobSpec
from .policy import decide


class Provider(Protocol):
    name: str

    def run(self, spec: JobSpec) -> JobResult: ...


def _now() -> datetime:
    return datetime.now(timezone.utc)


class PlacementDenied(RuntimeError):
    pass


class LocalProcessProvider:
    name = "local-process"

    def run(self, spec: JobSpec) -> JobResult:
        decision = decide(provider=self.name, data_class=spec.data_class.value)
        if not decision.allowed:
            raise PlacementDenied(f"{decision.reason_code}: {decision.message}")
        executable = shutil.which(spec.tool)
        if executable is None:
            raise PlacementDenied(f"tool_not_found: {spec.tool!r} is not on PATH")

        started = _now()
        with tempfile.TemporaryDirectory(prefix=f"spml-{spec.job_id}-") as tmp:
            try:
                proc = subprocess.run(
                    [executable, *spec.inputs],
                    cwd=tmp,
                    capture_output=True,
                    timeout=spec.timeout_seconds,
                    check=False,
                )
                exit_code = proc.returncode
                stdout = proc.stdout
            except subprocess.TimeoutExpired as exc:
                exit_code = 124
                stdout = exc.stdout or b""
            artifacts = sorted(p.name for p in Path(tmp).iterdir() if p.is_file())
        finished = _now()
        return JobResult(
            job_id=spec.job_id,
            exit_code=exit_code,
            provider=self.name,
            image_digest=spec.image_digest,
            stdout_sha256=hashlib.sha256(stdout).hexdigest(),
            artifacts=artifacts,
            started_at=started,
            finished_at=finished,
        )


class FakeProvider:
    """Deterministic provider for tests: no processes, canned result."""

    name = "fake"

    def __init__(self, exit_code: int = 0, stdout: bytes = b"ok\n") -> None:
        self._exit_code = exit_code
        self._stdout = stdout
        self.calls: list[JobSpec] = []

    def run(self, spec: JobSpec) -> JobResult:
        self.calls.append(spec)
        now = _now()
        return JobResult(
            job_id=spec.job_id,
            exit_code=self._exit_code,
            provider=self.name,
            image_digest=spec.image_digest,
            stdout_sha256=hashlib.sha256(self._stdout).hexdigest(),
            started_at=now,
            finished_at=now,
        )
