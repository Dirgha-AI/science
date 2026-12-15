"""External Mira provider: process boundary only, fail-closed (GPL-3.0 note).

Mira (`MIRA-Intelligence/mira`) is licensed GPL-3.0-or-later. Science/Labs
are Apache-2.0, so **no Mira code is copied, linked, or vendored here**.
This provider only *invokes* a user-installed `mira` binary as a separate
process (mere aggregation across a process boundary) and treats its stdout
as untrusted job output: hashed, receipted, and placed by the same policy
matrix as every other provider. Imaging/radiomics inputs are clinical-class
data, so cloud placement denies before any process starts.

This is an engineering boundary, not legal advice. If a future change needs
tighter coupling (in-process imports, shared data structures beyond
argv/stdout/files), stop and get counsel first.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from datetime import datetime, timezone
from hashlib import sha256

from .contracts import JobResult, JobSpec
from .policy import decide
from .providers import PlacementDenied

# JobSpec.tool values that map onto Mira skill invocations. The tool name is
# passed through as the skill argument; unknown tools still run only if the
# mira binary accepts them (its exit code is recorded honestly).
MIRA_TOOL_PREFIX = "mira:"


class MiraProvider:
    """Runs one JobSpec through a user-installed `mira` binary."""

    name = "mira"

    def __init__(self, binary: str | None = None) -> None:
        self._binary = binary

    def _resolve_binary(self) -> str | None:
        if self._binary:
            return self._binary if shutil.which(self._binary) else None
        env = os.environ.get("MIRA_BIN")
        if env:
            return env if shutil.which(env) else None
        return shutil.which("mira")

    def build_command(self, binary: str, spec: JobSpec) -> list[str]:
        skill = spec.tool.removeprefix(MIRA_TOOL_PREFIX)
        return [binary, "run", "--skill", skill, *spec.inputs]

    def run(self, spec: JobSpec) -> JobResult:
        decision = decide(provider=self.name, data_class=spec.data_class.value)
        if not decision.allowed:
            raise PlacementDenied(f"{decision.reason_code}: {decision.message}")
        binary = self._resolve_binary()
        if binary is None:
            raise PlacementDenied(
                "missing_mira_binary: install Mira separately (GPL-3.0; never vendored) or set MIRA_BIN"
            )
        started = datetime.now(timezone.utc)
        proc = subprocess.run(
            self.build_command(binary, spec),
            capture_output=True,
            timeout=spec.timeout_seconds,
            check=False,
        )
        finished = datetime.now(timezone.utc)
        return JobResult(
            job_id=spec.job_id,
            exit_code=proc.returncode,
            provider=self.name,
            image_digest=spec.image_digest,
            stdout_sha256=sha256(proc.stdout).hexdigest(),
            started_at=started,
            finished_at=finished,
        )
