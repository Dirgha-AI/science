"""SLURM backend: sacct accounting in the envelope, and honest refusals.

There is no SLURM on the build host, so every `sbatch`/`sacct` boundary in
this file is faked with canned cluster output. That is stated plainly: the
parser, the poll loop, the refusal paths and the envelope write are tested
offline against fixtures shaped like real `--parsable2` rows; no job was ever
submitted to a real cluster by this suite.
"""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest

from dirgha_science.envelope import RunEnvelope, verify_run
from dirgha_science.labs import providers_slurm
from dirgha_science.labs.contracts import DataClass, JobSpec
from dirgha_science.labs.policy import DATA_CLASSES, decide
from dirgha_science.labs.providers import PlacementDenied
from dirgha_science.labs.providers_slurm import (
    SacctAccounting,
    SacctParseError,
    SlurmProvider,
    parse_elapsed,
    parse_exit_code,
    parse_gpus,
    parse_memory_kb,
    parse_sacct_row,
    parse_submitted_job_id,
    record_accounting,
    slurm_time_limit,
)
from dirgha_science.labs.scheduler import run_batch
from dirgha_science.task import load_task

# ---------------------------------------------------------------------------
# Fixtures shaped like real `sacct --parsable2` output
# ---------------------------------------------------------------------------


def _row(
    job_id: str = "4711",
    state: str = "COMPLETED",
    elapsed: str = "00:01:42",
    cpus: str = "8",
    gres: str = "gpu:a100:2",
    rss: str = "1048576K",
    exit_code: str = "0:0",
) -> str:
    return f"{job_id}|{state}|{elapsed}|{cpus}|{gres}|{rss}|{exit_code}"


def _sacct(job_id: str = "4711", **kwargs: str) -> str:
    """A job row followed by the step rows sacct always appends."""

    return "\n".join(
        [
            _row(job_id=job_id, **kwargs),
            _row(job_id=f"{job_id}.batch", elapsed="00:01:41", cpus="", gres="", rss="524288K"),
            _row(job_id=f"{job_id}.extern", elapsed="00:01:42", cpus="8", gres="", rss="0K"),
        ]
    ) + "\n"


class FakeCluster:
    """`sbatch`/`sacct` at the subprocess boundary, with a fake clock."""

    def __init__(
        self,
        sacct_by_job: dict[str, list[str]],
        *,
        submit_ids: tuple[str, ...] = ("4711",),
        submit_rc: int = 0,
        submit_stdout: str | None = None,
        submit_stderr: str = "",
        sacct_rc: int = 0,
        sacct_stderr: str = "",
        job_output: bytes | None = b"cluster says hi\n",
    ) -> None:
        self.sacct_by_job = sacct_by_job
        self.submit_ids = list(submit_ids)
        self.submit_rc = submit_rc
        self.submit_stdout = submit_stdout
        self.submit_stderr = submit_stderr
        self.sacct_rc = sacct_rc
        self.sacct_stderr = sacct_stderr
        self.job_output = job_output
        self.commands: list[list[str]] = []
        self.sleeps: list[float] = []
        self.clock = 0.0

    def run(self, command, **kwargs):  # noqa: ANN001 - mimics subprocess.run
        self.commands.append(list(command))
        if Path(command[0]).stem == "sbatch":
            job_id = self.submit_ids.pop(0) if self.submit_ids else "4711"
            if self.job_output is not None:
                target = next(arg for arg in command if arg.startswith("--output="))
                Path(target.split("=", 1)[1].replace("%j", job_id)).write_bytes(self.job_output)
            stdout = self.submit_stdout if self.submit_stdout is not None else f"{job_id}\n"
            return SimpleNamespace(
                returncode=self.submit_rc, stdout=stdout, stderr=self.submit_stderr
            )
        job_id = command[command.index("--jobs") + 1]
        polls = self.sacct_by_job.get(job_id, [""])
        text = polls[0] if len(polls) == 1 else polls.pop(0)
        return SimpleNamespace(returncode=self.sacct_rc, stdout=text, stderr=self.sacct_stderr)

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.clock += seconds


@pytest.fixture
def install(monkeypatch):
    def _install(cluster: FakeCluster) -> FakeCluster:
        monkeypatch.setattr(providers_slurm.subprocess, "run", cluster.run)
        monkeypatch.setattr(providers_slurm, "_monotonic", lambda: cluster.clock)
        monkeypatch.setattr(providers_slurm, "_sleep", cluster.sleep)
        monkeypatch.setattr(providers_slurm.shutil, "which", lambda name: f"/usr/bin/{name}")
        return cluster

    return _install


def _spec(
    job_id: str = "job-slurm",
    data_class: DataClass = DataClass.PUBLIC,
    timeout_seconds: int = 30,
) -> JobSpec:
    return JobSpec(
        job_id=job_id,
        tool="python3",
        image_digest="sha256:slurm",
        inputs=["train.py"],
        data_class=data_class,
        timeout_seconds=timeout_seconds,
    )


def _provider() -> SlurmProvider:
    return SlurmProvider(poll_interval_seconds=10.0)


def _refusal(provider: SlurmProvider, spec: JobSpec, install, cluster) -> str:
    install(cluster)
    with pytest.raises(PlacementDenied) as excinfo:
        provider.run(spec)
    return str(excinfo.value)


# ---------------------------------------------------------------------------
# Placement policy: the cluster is self-hosted infrastructure
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("data_class", sorted(DATA_CLASSES))
def test_slurm_is_a_registered_self_hosted_provider(data_class: str) -> None:
    decision = decide(provider="slurm", data_class=data_class)
    assert decision.allowed is True
    assert decision.reason_code == "allowed"


def test_provider_matches_the_scheduler_protocol() -> None:
    provider = SlurmProvider()
    assert provider.name == "slurm"
    assert callable(provider.run)


def test_submit_and_accounting_commands_are_built_from_the_spec() -> None:
    spec = _spec(timeout_seconds=600)
    provider = SlurmProvider(partition="gpu", account="lab-project")
    workdir = Path("/tmp/work")
    submit = provider.build_submit_command(spec, workdir)

    assert submit[0] == "sbatch"
    assert "--parsable" in submit
    assert "--job-name=spml-job-slurm" in submit
    assert f"--chdir={workdir}" in submit
    assert f"--output={workdir / 'slurm-%j.out'}" in submit
    assert "--time=00:10:00" in submit
    assert "--partition=gpu" in submit and "--account=lab-project" in submit
    assert submit[-2] == "--wrap"
    assert submit[-1] == "python3 train.py"

    sacct = provider.build_sacct_command("4711")
    assert sacct[:5] == ["sacct", "--noheader", "--parsable2", "--jobs", "4711"]
    assert sacct[5] == "--format=JobID,State,Elapsed,AllocCPUS,AllocGRES,MaxRSS,ExitCode"


# ---------------------------------------------------------------------------
# Field parsers
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("00:01:42", 102),
        ("01:02:03", 3723),
        ("1-02:03:04", 93784),
        ("02:03", 123),
        ("00:00:00", 0),
        ("", None),
        ("Unknown", None),
        ("INVALID", None),
        ("banana", None),
    ],
)
def test_parse_elapsed(text: str, expected: int | None) -> None:
    assert parse_elapsed(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1048576K", 1048576),
        ("1234", 1234),
        ("1.5M", 1536),
        ("2G", 2 * 1024**2),
        ("N/A", None),
        ("", None),
        (".", None),
    ],
)
def test_parse_memory_kb(text: str, expected: int | None) -> None:
    assert parse_memory_kb(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("gpu:a100:2", 2),
        ("gpu:2", 2),
        ("gpu:1g.5gb:4,mps:100", 4),
        ("gpu:a100", 1),
        ("disk:10G", None),
        ("N/A", None),
        ("", None),
    ],
)
def test_parse_gpus(text: str, expected: int | None) -> None:
    assert parse_gpus(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [("0:0", (0, 0)), ("3:0", (3, 0)), ("0:9", (0, 9)), ("137:0", (137, 0)), ("", None), ("junk", None)],
)
def test_parse_exit_code(text: str, expected: tuple[int, int] | None) -> None:
    assert parse_exit_code(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [("4711\n", "4711"), ("4711;cluster-a\n", "4711"), ("sbatch: error: bad\n", None), ("", None)],
)
def test_parse_submitted_job_id(text: str, expected: str | None) -> None:
    assert parse_submitted_job_id(text) == expected


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [(1, "00:01:00"), (30, "00:01:00"), (60, "00:01:00"), (61, "00:02:00"), (600, "00:10:00"), (7200, "02:00:00")],
)
def test_slurm_time_limit_rounds_up(seconds: int, expected: str) -> None:
    assert slurm_time_limit(seconds) == expected


# ---------------------------------------------------------------------------
# Row parsing
# ---------------------------------------------------------------------------


def test_parse_row_reads_the_job_row_and_skips_steps() -> None:
    accounting = parse_sacct_row(_sacct(), "4711")
    assert accounting is not None
    assert accounting.job_id == "4711"
    assert accounting.state == "completed"
    assert accounting.exit_code == 0
    assert accounting.elapsed_seconds == 102
    assert accounting.allocated_cpus == 8
    assert accounting.allocated_gpus == 2
    assert accounting.max_rss_kb == 1048576
    # Step rows carry .batch/.extern suffixes and never win.
    assert accounting.max_rss_kb != 524288


def test_parse_row_absent_job_returns_none() -> None:
    assert parse_sacct_row(_sacct(), "9999") is None
    assert parse_sacct_row("", "4711") is None


def test_parse_row_normalises_state_spellings() -> None:
    assert parse_sacct_row(_sacct(state="CANCELLED by 1000"), "4711").state == "cancelled"
    assert parse_sacct_row(_sacct(state="CANCELLED+"), "4711").state == "cancelled"
    assert parse_sacct_row(_sacct(state="OUT_OF_MEMORY"), "4711").state == "out_of_memory"


def test_unparsable_row_raises_a_named_reason() -> None:
    with pytest.raises(SacctParseError) as excinfo:
        parse_sacct_row(_sacct(elapsed="banana"), "4711")
    assert excinfo.value.reason == "sacct_unparsable"
    with pytest.raises(SacctParseError) as excinfo:
        parse_sacct_row(_sacct(exit_code="no"), "4711")
    assert excinfo.value.reason == "sacct_unparsable"


def test_accounting_usage_and_payload_shapes() -> None:
    accounting = SacctAccounting(
        job_id="4711",
        state="completed",
        exit_code=0,
        signal=0,
        elapsed_seconds=102,
        allocated_cpus=8,
        allocated_gpus=2,
        max_rss_kb=1048576,
    )
    assert accounting.usage() == {
        "elapsed_seconds": 102,
        "cpus_allocated": 8,
        "gpus_allocated": 2,
        "max_rss_kb": 1048576,
    }
    payload = accounting.to_payload()
    assert payload["job_id"] == "4711" and payload["state"] == "completed"
    assert all(isinstance(value, (str, int, type(None))) for value in payload.values())


# ---------------------------------------------------------------------------
# Refusal paths: named reasons, nothing pretending
# ---------------------------------------------------------------------------


def test_missing_sbatch_refuses_before_anything_is_spawned(monkeypatch) -> None:
    spawned: list[list[str]] = []
    monkeypatch.setattr(providers_slurm.subprocess, "run", lambda cmd, **kw: spawned.append(list(cmd)))
    monkeypatch.setattr(
        providers_slurm.shutil, "which", lambda name: None if name == "sbatch" else "/usr/bin/sacct"
    )
    with pytest.raises(PlacementDenied) as excinfo:
        _provider().run(_spec())
    assert str(excinfo.value).startswith("sbatch_not_found")
    assert spawned == []


def test_missing_sacct_refuses_before_a_job_is_queued(monkeypatch) -> None:
    spawned: list[list[str]] = []
    monkeypatch.setattr(providers_slurm.subprocess, "run", lambda cmd, **kw: spawned.append(list(cmd)))
    monkeypatch.setattr(
        providers_slurm.shutil, "which", lambda name: None if name == "sacct" else "/usr/bin/sbatch"
    )
    with pytest.raises(PlacementDenied) as excinfo:
        _provider().run(_spec())
    assert str(excinfo.value).startswith("sacct_not_found")
    assert spawned == []


def test_sbatch_failure_names_the_exit_and_the_stderr(install) -> None:
    cluster = FakeCluster({}, submit_rc=1, submit_stderr="sbatch: error: invalid partition specified\n")
    message = _refusal(_provider(), _spec(), install, cluster)
    assert message.startswith("sbatch_failed: sbatch exited 1")
    assert "invalid partition" in message


def test_sbatch_without_a_job_id_is_missing_not_a_success(install) -> None:
    cluster = FakeCluster({}, submit_stdout="\n")
    message = _refusal(_provider(), _spec(), install, cluster)
    assert message.startswith("job_id_missing")


def test_sacct_failure_names_the_exit(install) -> None:
    cluster = FakeCluster({"4711": [""]}, sacct_rc=1, sacct_stderr="sacct: error: unable to query\n")
    message = _refusal(_provider(), _spec(), install, cluster)
    assert message.startswith("sacct_failed: sacct exited 1")


def test_job_that_stays_pending_never_pretends_to_have_run(install) -> None:
    cluster = FakeCluster({"4711": [_sacct(state="PENDING", elapsed="00:00:00") + ""]})
    message = _refusal(_provider(), _spec(timeout_seconds=30), install, cluster)
    assert message.startswith("job_never_started")
    assert "pending" in message


def test_job_cancelled_before_it_ran_is_a_named_refusal(install) -> None:
    cluster = FakeCluster({"4711": [_sacct(state="CANCELLED by 1000", elapsed="00:00:00")]})
    message = _refusal(_provider(), _spec(), install, cluster)
    assert message.startswith("job_never_started")
    assert "without running" in message


def test_job_still_running_at_the_deadline_refuses(install) -> None:
    cluster = FakeCluster({"4711": [_sacct(state="RUNNING", elapsed="00:00:05")]})
    message = _refusal(_provider(), _spec(timeout_seconds=30), install, cluster)
    assert message.startswith("slurm_timeout")
    assert "running" in message
    assert len(cluster.sleeps) == 3  # 30 s budget, 10 s poll interval


def test_no_accounting_row_at_the_deadline_refuses(install) -> None:
    message = _refusal(_provider(), _spec(timeout_seconds=20), install, FakeCluster({"4711": [""]}))
    assert message.startswith("sacct_missing_row")


def test_unknown_state_refuses_instead_of_guessing(install) -> None:
    cluster = FakeCluster({"4711": [_sacct(state="FROBNICATED", elapsed="00:00:01")]})
    message = _refusal(_provider(), _spec(), install, cluster)
    assert message.startswith("unknown_job_state")


# ---------------------------------------------------------------------------
# A job that runs: the cluster's numbers become the result's numbers
# ---------------------------------------------------------------------------


def test_completed_job_carries_sacct_accounting_into_the_result(install) -> None:
    cluster = install(
        FakeCluster(
            {
                "4711": [
                    _sacct(state="PENDING", elapsed="00:00:00"),
                    _sacct(state="RUNNING", elapsed="00:00:30"),
                    _sacct(),
                ]
            }
        )
    )
    result, accounting = _provider().run_accounted(_spec())

    assert result.provider == "slurm"
    assert result.exit_code == 0
    assert result.usage == {
        "elapsed_seconds": 102,
        "cpus_allocated": 8,
        "gpus_allocated": 2,
        "max_rss_kb": 1048576,
    }
    assert result.artifacts == ["slurm-4711.out"]
    assert result.stdout_sha256 == sha256(b"cluster says hi\n").hexdigest()
    assert accounting.state == "completed"
    assert accounting.job_id == "4711"
    # Two waits: pending -> running -> completed.
    assert len(cluster.sleeps) == 2
    submit_cmd, sacct_cmd = cluster.commands[0], cluster.commands[1]
    assert submit_cmd[0] == "/usr/bin/sbatch"
    assert sacct_cmd[:5] == ["/usr/bin/sacct", "--noheader", "--parsable2", "--jobs", "4711"]


def test_failed_job_keeps_the_cluster_exit_code(install) -> None:
    install(FakeCluster({"4711": [_sacct(state="FAILED", elapsed="00:00:05", exit_code="1:0")]}))
    result = _provider().run(_spec())
    assert result.exit_code == 1
    assert result.usage["elapsed_seconds"] == 5


def test_signal_death_becomes_128_plus_signal(install) -> None:
    install(FakeCluster({"4711": [_sacct(state="CANCELLED", elapsed="00:00:05", exit_code="0:9")]}))
    result, accounting = _provider().run_accounted(_spec())
    assert result.exit_code == 137
    assert accounting.signal == 9
    assert accounting.exit_code == 137


def test_batch_through_the_scheduler_protocol(install) -> None:
    install(
        FakeCluster(
            {
                "4711": [_sacct(job_id="4711")],
                "4712": [_sacct(job_id="4712", elapsed="00:02:00")],
            },
            submit_ids=("4711", "4712"),
        )
    )
    results = run_batch([_spec(job_id="job-b"), _spec(job_id="job-a")], _provider(), max_parallel=1)
    assert [result.job_id for result in results] == ["job-a", "job-b"]
    assert [result.usage["elapsed_seconds"] for result in results] == [120, 102]


# ---------------------------------------------------------------------------
# The envelope: accounting is written and verifies offline
# ---------------------------------------------------------------------------

_SPEC = {
    "task_id": "mini",
    "version": "0.1.0",
    "metric": "score",
    "direction": "maximize",
    "budgets": {"tokens": 0, "usd": 0.0, "wallclock_s": 60},
    "seeds": [1],
    "policy_ref": None,
    "trusted": True,
}


def _task_dir(base: Path) -> Path:
    task = base / "mini"
    (task / "program_0").mkdir(parents=True)
    (task / "task.md").write_text("# mini task\n", encoding="utf-8")
    (task / "spec.json").write_text(json.dumps(_SPEC, indent=2) + "\n", encoding="utf-8")
    (task / "evaluate.py").write_text("print('{\"score\": 1.0}')\n", encoding="utf-8")
    (task / "program_0" / "main.py").write_text("1.0\n", encoding="utf-8")
    return task


def test_accounting_lands_in_a_verifiable_envelope(tmp_path: Path) -> None:
    task = load_task(_task_dir(tmp_path))
    run_dir = tmp_path / "run"
    envelope = RunEnvelope(run_dir, task, agent="w45", model="fake-cluster")
    accounting = SacctAccounting(
        job_id="4711",
        state="completed",
        exit_code=0,
        signal=0,
        elapsed_seconds=102,
        allocated_cpus=8,
        allocated_gpus=2,
        max_rss_kb=1048576,
    )
    head = record_accounting(envelope, accounting)
    envelope.write_receipt()

    report = verify_run(run_dir)
    assert report.ok, report.errors
    assert report.head_hash == head

    events = [json.loads(line) for line in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    assert events[-1]["type"] == "cluster_accounting"
    payload = events[-1]["payload"]
    assert payload == {
        "provider": "slurm",
        "job_id": "4711",
        "state": "completed",
        "exit_code": 0,
        "signal": 0,
        "elapsed_seconds": 102,
        "allocated_cpus": 8,
        "allocated_gpus": 2,
        "max_rss_kb": 1048576,
    }


def test_a_tampered_accounting_event_breaks_the_chain(tmp_path: Path) -> None:
    task = load_task(_task_dir(tmp_path))
    run_dir = tmp_path / "run"
    envelope = RunEnvelope(run_dir, task, agent="w45", model="fake-cluster")
    record_accounting(
        envelope,
        SacctAccounting(
            job_id="4711",
            state="completed",
            exit_code=0,
            signal=0,
            elapsed_seconds=102,
            allocated_cpus=8,
            allocated_gpus=2,
            max_rss_kb=1048576,
        ),
    )
    envelope.write_receipt()

    events_path = run_dir / "events.jsonl"
    events = [json.loads(line) for line in events_path.read_text(encoding="utf-8").splitlines()]
    events[-1]["payload"]["allocated_gpus"] = 0  # claim the cluster charged no GPU
    events_path.write_text(
        "\n".join(json.dumps(event, sort_keys=True) for event in events) + "\n", encoding="utf-8"
    )

    report = verify_run(run_dir)
    assert report.ok is False
    assert any("hash mismatch" in error for error in report.errors)
