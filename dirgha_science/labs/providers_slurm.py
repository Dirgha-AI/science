"""SLURM provider: submit with `sbatch`, account with `sacct`.

The scheduler interface is `providers.Provider` - one `name` and one
`run(spec) -> JobResult` - so `scheduler.run_batch` drives a cluster exactly
the way it drives `local-process`. What the cluster charged is taken from the
cluster's own accounting, not from our wall clock: `sacct` supplies the job
id, the final state, elapsed time, allocated CPUs and GPUs, max RSS and the
batch exit code. Those numbers land in `JobResult.usage`, and
`record_accounting` writes the same row into a run envelope as a
`cluster_accounting` event, so a cluster run is as accountable as a local one.

Fail closed: no `sbatch` or no `sacct` on the host, an `sbatch` that exits
non-zero or prints no job id, a job that ends before it ever ran, a job still
active past the spec's timeout, a missing accounting row and an unparsable
accounting row each deny with a named reason. Both tools are resolved before
anything is submitted, so a job is never queued that this backend cannot
account for.
"""

from __future__ import annotations

import math
import shlex
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Protocol

from .contracts import JobResult, JobSpec
from .policy import decide
from .providers import PlacementDenied

SLURM_PROVIDER_NAME = "slurm"

# Field order is fixed here and reused by the command builder, so the parser
# and the query can never drift apart.
SACCT_FIELDS = (
    "JobID",
    "State",
    "Elapsed",
    "AllocCPUS",
    "AllocGRES",
    "MaxRSS",
    "ExitCode",
)

# SLURM's own state vocabulary, lower-cased and split into what a poller must
# do with it. Anything outside these three sets is refused, not guessed at.
_TERMINAL_STATES = frozenset(
    {
        "boot_fail",
        "cancelled",
        "completed",
        "deadline",
        "failed",
        "node_fail",
        "out_of_memory",
        "preempted",
        "revoked",
        "special_exit",
        "timeout",
    }
)
_RUNNING_STATES = frozenset(
    {
        "completing",
        "configuring",
        "power_up_node",
        "resizing",
        "running",
        "signaling",
        "stage_out",
        "suspended",
    }
)
_PENDING_STATES = frozenset(
    {
        "held",
        "pending",
        "requeue_fed",
        "requeue_hold",
        "requeued",
    }
)

_UNKNOWN_FIELD = frozenset({"", "-", "n/a", "na", "none", "unknown", "invalid", "not available"})
_MEMORY_UNITS_KB = {"k": 1, "m": 1024, "g": 1024**2, "t": 1024**3}


class SacctParseError(ValueError):
    """An accounting row that cannot be read without inventing a number."""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(f"{reason}: {message}")
        self.reason = reason
        self.message = message


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _monotonic() -> float:
    return time.monotonic()


def _sleep(seconds: float) -> None:
    time.sleep(seconds)


def _tail(text: str | None, limit: int = 200) -> str:
    cleaned = " ".join((text or "").split())
    return cleaned[-limit:]


def _is_unknown(raw: str) -> bool:
    return raw.strip().lower() in _UNKNOWN_FIELD


def normalize_state(raw: str) -> str:
    """`CANCELLED by 1000`, `CANCELLED+`, `COMPLETED` -> one lower-case token."""

    return raw.strip().split(" ", 1)[0].rstrip("+").lower()


def parse_elapsed(text: str) -> int | None:
    """`[[days-]HH:]MM:SS` -> seconds; None when the field says nothing."""

    raw = text.strip()
    if _is_unknown(raw):
        return None
    days = 0
    if "-" in raw:
        head, _, raw = raw.partition("-")
        if not head.strip().isdigit():
            return None
        days = int(head)
    parts = raw.split(":")
    if not 1 <= len(parts) <= 3 or not all(part.isdigit() for part in parts):
        return None
    numbers = [int(part) for part in parts]
    if len(numbers) == 3:
        hours, minutes, seconds = numbers
    elif len(numbers) == 2:
        hours, (minutes, seconds) = 0, numbers
    else:
        hours, minutes, seconds = 0, 0, numbers[0]
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


def parse_memory_kb(text: str) -> int | None:
    """`1234K`, `1.5M`, `2G`, `1234` (MaxRSS defaults to K) -> KiB."""

    raw = text.strip()
    if _is_unknown(raw):
        return None
    scale = 1
    if raw[-1].lower() in _MEMORY_UNITS_KB:
        scale = _MEMORY_UNITS_KB[raw[-1].lower()]
        raw = raw[:-1]
    try:
        value = float(raw)
    except ValueError:
        return None
    if not math.isfinite(value) or value < 0:
        return None
    return int(round(value * scale))


def parse_gpus(text: str) -> int | None:
    """`gpu:a100:2`, `gpu:2`, `gpu:1g.5gb:2,mps:100` -> GPU count; None if absent."""

    raw = text.strip()
    if _is_unknown(raw):
        return None
    total = 0
    saw_gpu = False
    for entry in raw.split(","):
        tokens = [token for token in entry.strip().split(":") if token]
        if not tokens or not any(token.lower() == "gpu" for token in tokens):
            continue
        numeric = [token for token in tokens if token.isdigit()]
        total += int(numeric[-1]) if numeric else 1
        saw_gpu = True
    return total if saw_gpu else None


def parse_exit_code(text: str) -> tuple[int, int] | None:
    """`0:0` (code:signal) -> (code, signal); None when unusable."""

    raw = text.strip()
    if _is_unknown(raw):
        return None
    code, _, signal = raw.partition(":")
    if not code.strip().isdigit():
        return None
    signal_text = signal.strip()
    return int(code), int(signal_text) if signal_text.isdigit() else 0


def parse_submitted_job_id(stdout: str) -> str | None:
    """`sbatch --parsable` prints `<jobid>[;<cluster>]`; take the digits."""

    for line in stdout.splitlines():
        token = line.strip().split(";", 1)[0].strip()
        if token.isdigit():
            return token
    return None


def slurm_time_limit(seconds: int) -> str:
    """Spec budget -> `--time` value, rounded up to whole minutes (min 1)."""

    minutes = max(1, math.ceil(seconds / 60))
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02d}:{minutes:02d}:00"


@dataclass(frozen=True)
class SacctAccounting:
    """One job's accounting row, as the cluster reported it."""

    job_id: str
    state: str
    exit_code: int
    signal: int
    elapsed_seconds: int | None
    allocated_cpus: int | None
    allocated_gpus: int | None
    max_rss_kb: int | None

    def usage(self) -> dict[str, int]:
        """The numeric part, in the `JobResult.usage` (str -> int) contract."""

        usage: dict[str, int] = {}
        if self.elapsed_seconds is not None:
            usage["elapsed_seconds"] = self.elapsed_seconds
        if self.allocated_cpus is not None:
            usage["cpus_allocated"] = self.allocated_cpus
        if self.allocated_gpus is not None:
            usage["gpus_allocated"] = self.allocated_gpus
        if self.max_rss_kb is not None:
            usage["max_rss_kb"] = self.max_rss_kb
        return usage

    def to_payload(self) -> dict[str, str | int | None]:
        """The full row for the run envelope (state and ids stay strings)."""

        return {
            "provider": SLURM_PROVIDER_NAME,
            "job_id": self.job_id,
            "state": self.state,
            "exit_code": self.exit_code,
            "signal": self.signal,
            "elapsed_seconds": self.elapsed_seconds,
            "allocated_cpus": self.allocated_cpus,
            "allocated_gpus": self.allocated_gpus,
            "max_rss_kb": self.max_rss_kb,
        }


def _accounting_from_fields(fields: list[str]) -> SacctAccounting:
    job_id, state_raw, elapsed_raw, cpus_raw, gres_raw, rss_raw, exit_raw = fields[:7]
    state = normalize_state(state_raw)
    if not state:
        raise SacctParseError("sacct_unparsable", f"job {job_id}: empty State field")
    exit_pair = parse_exit_code(exit_raw)
    if exit_pair is None:
        raise SacctParseError(
            "sacct_unparsable", f"job {job_id}: ExitCode {exit_raw!r} is not '<code>:<signal>'"
        )
    code, signal = exit_pair
    elapsed = parse_elapsed(elapsed_raw)
    if elapsed is None and not _is_unknown(elapsed_raw):
        raise SacctParseError(
            "sacct_unparsable", f"job {job_id}: Elapsed {elapsed_raw!r} is not a SLURM duration"
        )
    cpus = int(cpus_raw) if cpus_raw.strip().isdigit() else None
    return SacctAccounting(
        job_id=job_id,
        state=state,
        exit_code=code if signal == 0 else 128 + signal,
        signal=signal,
        elapsed_seconds=elapsed,
        allocated_cpus=cpus,
        allocated_gpus=parse_gpus(gres_raw),
        max_rss_kb=parse_memory_kb(rss_raw),
    )


def parse_sacct_row(text: str, job_id: str) -> SacctAccounting | None:
    """Pick the top-level row for `job_id`; step rows (`.batch`, `.extern`) are skipped."""

    for line in text.splitlines():
        if not line.strip():
            continue
        fields = [field.strip() for field in line.split("|")]
        if len(fields) < len(SACCT_FIELDS):
            fields += [""] * (len(SACCT_FIELDS) - len(fields))
        if fields[0] != job_id:
            continue
        return _accounting_from_fields(fields)
    return None


class _EnvelopeLike(Protocol):
    def record(self, event_type: str, payload: dict) -> str: ...


def record_accounting(envelope: _EnvelopeLike, accounting: SacctAccounting) -> str:
    """Write the cluster's own numbers into the run envelope, hash-chained."""

    return envelope.record("cluster_accounting", accounting.to_payload())


class SlurmProvider:
    """`Provider` over a SLURM cluster: one sbatch, poll sacct, keep the row."""

    name = SLURM_PROVIDER_NAME

    def __init__(
        self,
        *,
        partition: str | None = None,
        account: str | None = None,
        poll_interval_seconds: float = 10.0,
        submit_timeout_seconds: float = 60.0,
        sbatch_path: str | None = None,
        sacct_path: str | None = None,
    ) -> None:
        self.partition = partition
        self.account = account
        self.poll_interval_seconds = poll_interval_seconds
        self.submit_timeout_seconds = submit_timeout_seconds
        self._sbatch = sbatch_path
        self._sacct = sacct_path

    # -- command construction (pure, unit-tested) -------------------------

    def build_submit_command(
        self, spec: JobSpec, workdir: Path, sbatch: str = "sbatch"
    ) -> list[str]:
        command = [
            sbatch,
            "--parsable",
            f"--job-name=spml-{spec.job_id}",
            f"--chdir={workdir}",
            f"--output={Path(workdir) / 'slurm-%j.out'}",
            f"--time={slurm_time_limit(spec.timeout_seconds)}",
        ]
        if self.partition:
            command.append(f"--partition={self.partition}")
        if self.account:
            command.append(f"--account={self.account}")
        command += ["--wrap", shlex.join([spec.tool, *spec.inputs])]
        return command

    def build_sacct_command(self, job_id: str, sacct: str = "sacct") -> list[str]:
        return [
            sacct,
            "--noheader",
            "--parsable2",
            "--jobs",
            str(job_id),
            "--format=" + ",".join(SACCT_FIELDS),
        ]

    # -- the scheduler interface ------------------------------------------

    def run(self, spec: JobSpec) -> JobResult:
        result, _ = self.run_accounted(spec)
        return result

    def run_accounted(self, spec: JobSpec) -> tuple[JobResult, SacctAccounting]:
        decision = decide(provider=self.name, data_class=spec.data_class.value)
        if not decision.allowed:
            raise PlacementDenied(f"{decision.reason_code}: {decision.message}")

        sbatch = self._sbatch or shutil.which("sbatch")
        if sbatch is None:
            raise PlacementDenied("sbatch_not_found: 'sbatch' is not on PATH")
        sacct = self._sacct or shutil.which("sacct")
        if sacct is None:
            raise PlacementDenied("sacct_not_found: 'sacct' is not on PATH")

        workdir = Path(tempfile.mkdtemp(prefix=f"spml-{spec.job_id}-"))
        started = _now()
        submitted = subprocess.run(
            self.build_submit_command(spec, workdir, sbatch),
            capture_output=True,
            text=True,
            timeout=self.submit_timeout_seconds,
            check=False,
        )
        if submitted.returncode != 0:
            raise PlacementDenied(
                f"sbatch_failed: sbatch exited {submitted.returncode}: {_tail(submitted.stderr)}"
            )
        job_id = parse_submitted_job_id(submitted.stdout)
        if job_id is None:
            raise PlacementDenied(
                f"job_id_missing: sbatch exited 0 without a job id "
                f"(stdout {_tail(submitted.stdout)!r})"
            )

        accounting = self._await_accounting(spec, job_id, sacct)
        finished = _now()

        stdout_path = workdir / f"slurm-{job_id}.out"
        artifacts = [stdout_path.name] if stdout_path.is_file() else []
        payload = stdout_path.read_bytes() if artifacts else b""
        result = JobResult(
            job_id=spec.job_id,
            exit_code=accounting.exit_code,
            provider=self.name,
            image_digest=spec.image_digest,
            stdout_sha256=sha256(payload).hexdigest(),
            artifacts=artifacts,
            usage=accounting.usage(),
            started_at=started,
            finished_at=finished,
        )
        return result, accounting

    def _await_accounting(
        self, spec: JobSpec, job_id: str, sacct: str
    ) -> SacctAccounting:
        deadline = _monotonic() + spec.timeout_seconds
        ran = False
        while True:
            queried = subprocess.run(
                self.build_sacct_command(job_id, sacct),
                capture_output=True,
                text=True,
                timeout=self.submit_timeout_seconds,
                check=False,
            )
            if queried.returncode != 0:
                raise PlacementDenied(
                    f"sacct_failed: sacct exited {queried.returncode}: {_tail(queried.stderr)}"
                )
            try:
                accounting = parse_sacct_row(queried.stdout, job_id)
            except SacctParseError as exc:
                raise PlacementDenied(f"{exc.reason}: {exc.message}") from exc

            if accounting is not None:
                if accounting.state in _TERMINAL_STATES:
                    if accounting.state != "completed" and not (
                        ran or (accounting.elapsed_seconds or 0) > 0
                    ):
                        raise PlacementDenied(
                            f"job_never_started: job {job_id} ended in state "
                            f"{accounting.state!r} without running"
                        )
                    return accounting
                if accounting.state not in _RUNNING_STATES | _PENDING_STATES:
                    raise PlacementDenied(
                        f"unknown_job_state: job {job_id} reported state "
                        f"{accounting.state!r}, which this backend does not know"
                    )
                if accounting.state in _RUNNING_STATES or (accounting.elapsed_seconds or 0) > 0:
                    ran = True

            if _monotonic() >= deadline:
                if accounting is None:
                    raise PlacementDenied(
                        f"sacct_missing_row: no sacct row for job {job_id} "
                        f"within {spec.timeout_seconds}s"
                    )
                if ran:
                    raise PlacementDenied(
                        f"slurm_timeout: job {job_id} still {accounting.state!r} "
                        f"after {spec.timeout_seconds}s"
                    )
                raise PlacementDenied(
                    f"job_never_started: job {job_id} stayed {accounting.state!r} "
                    f"for {spec.timeout_seconds}s and never ran"
                )
            _sleep(self.poll_interval_seconds)
