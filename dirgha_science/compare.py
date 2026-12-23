"""Compare two runs on one metric: a bootstrap interval and a signed record.

The gap register (S4) asks for the sentence a scientist actually needs — "A is
better than B" with a test, not two numbers side by side. ``compare`` reads each
run's *recorded* metric out of its own verified envelope, so a comparison can
never be built on a number the run does not carry, and writes the result as a
receipt in the existing Ed25519 format (``labs/receipts.py``), binding the run
ids, their manifest and receipt digests, the metric, the seed, the resample
count and the interval.

What an interval needs
--------------------------------
A bootstrap interval estimates how far a difference would move if the draw were
repeated, so it needs observations to resample. A run supplies them in two
shapes, both read from its sealed evaluation payload:

* **a vector** — the verdict payload carries the metric as a list of
  per-observation values (one per item, seed or fold), e.g.
  ``{"score": 0.9, "item_scores": [0.8, 0.95, ...]}``;
* **several runs per arm** — one value per run, e.g. the same task re-run under
  five seeds. Each run is then one observation.

A single run recording a single number is a point estimate. ``compare`` refuses
it with ``insufficient-samples`` instead of printing a zero-width interval that
would read as certainty.

Design, and what the record states
----------------------------------
``delta = mean(candidate) - mean(baseline)``. The default is the **unpaired**
two-sample bootstrap (resample each arm with its own size), because pairing is
a property of the experimental design and assuming it where it does not hold
understates the variance. ``paired=True`` resamples paired differences, for the
matched design where observation *i* in each arm is the same item, seed or
fold; the design is written into the record either way.

The interval is a **studentized** bootstrap step (bootstrap-t) at ``level``
0.95 over ``resamples`` 10,000 with ``seed`` 0, all signed into the record.
The studentized step divides each resample's discrepancy by its own standard
error, because on the twelve-to-forty observations a run usually holds the
plain percentile interval covers the truth about 90-94% of the time against a
nominal 95% — an interval that quietly overclaims is the failure this module
exists to prevent. ``method="percentile"`` remains available and is recorded
either way. ``random.Random(seed)`` makes the interval reproducible: an
auditor re-derives it from the values in the record, and
``verify_comparison`` does exactly that.

Refusals are named, never silent, and never a number:

=============== ==========================================================
``run-missing``            no such run directory
``run-not-a-run``          the directory is not a run envelope
``receipt-unverified``     the run's envelope does not verify (tampered)
``receipt-unsigned``       chain-only receipt and ``allow_unsigned`` is false
``metric-missing``         the run records no value under that metric name
``metric-not-numeric``     the metric is not a finite number or a list of them
``unconverged-sweep``      a convergence block reports ``converged: false``
``convergence-block-invalid`` a convergence block is malformed
``insufficient-samples``   fewer than two observations in an arm
``ambiguous-arms``         the run ids do not name two arms
``duplicate-run``          the same run id appears twice
``empty-arm``              one arm has no runs
``unpaired-design``        ``paired=True`` with unequal observation counts
``invalid-bootstrap``      level/resample count outside the accepted range
=============== ==========================================================

An unconverged sweep is a **refusal**, not a footnote, matching
``convergence.py``: ``converged: false`` already means "the evaluator's number
is dropped", so a comparison that carried it would launder a refusal into a
delta.
"""
from __future__ import annotations

import json
import math
import random
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__
from .convergence import (
    REFUSAL_CONVERGENCE_BLOCK_INVALID,
    REFUSAL_UNCONVERGED_SWEEP,
    refusal_reason as convergence_refusal,
)
from .envelope import verify_run
from .labs.receipts import sha256_hex, sign_receipt, verify_receipt

COMPARISON_SCHEMA = "dirgha.comparison/v1"
RECORD_NAME = "comparison.json"

DEFAULT_LEVEL = 0.95
DEFAULT_RESAMPLES = 10_000
DEFAULT_SEED = 0
DEFAULT_METHOD = "studentized"
METHODS = ("studentized", "percentile")
MIN_RESAMPLES = 100
MAX_RESAMPLES = 100_000
MIN_OBSERVATIONS = 2

ARMS = ("baseline", "candidate")

REFUSAL_RUN_MISSING = "run-missing"
REFUSAL_NOT_A_RUN = "run-not-a-run"
REFUSAL_RECEIPT_UNVERIFIED = "receipt-unverified"
REFUSAL_RECEIPT_UNSIGNED = "receipt-unsigned"
REFUSAL_METRIC_MISSING = "metric-missing"
REFUSAL_METRIC_NOT_NUMERIC = "metric-not-numeric"
REFUSAL_INSUFFICIENT_SAMPLES = "insufficient-samples"
REFUSAL_AMBIGUOUS_ARMS = "ambiguous-arms"
REFUSAL_DUPLICATE_RUN = "duplicate-run"
REFUSAL_EMPTY_ARM = "empty-arm"
REFUSAL_UNPAIRED_DESIGN = "unpaired-design"
REFUSAL_INVALID_BOOTSTRAP = "invalid-bootstrap"

_MISSING = object()
_REQUIRED_FILES = ("manifest.json", "events.jsonl", "receipt.json")


class ComparisonRefused(Exception):
    """A comparison was refused; ``reason`` is the greppable name."""

    def __init__(self, reason: str, detail: str = "") -> None:
        self.reason = reason
        self.detail = detail
        super().__init__(f"{reason}: {detail}" if detail else reason)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _id_list(values: Any, name: str) -> list[str]:
    if isinstance(values, str):
        return [values]
    if not isinstance(values, Iterable):
        raise ComparisonRefused(REFUSAL_AMBIGUOUS_ARMS, f"{name} must be run ids")
    ids = list(values)
    for run_id in ids:
        if not isinstance(run_id, str) or not run_id.strip():
            raise ComparisonRefused(
                REFUSAL_AMBIGUOUS_ARMS, f"{name} must hold non-empty run ids"
            )
    return ids


def split_arms(run_ids: Any) -> dict[str, list[str]]:
    """Resolve ``run_ids`` into two named arms.

    Accepted forms: a sequence of exactly two ids ``[baseline, candidate]``, or
    a mapping ``{"baseline": [...], "candidate": [...]}`` when an arm holds
    several replicate runs. Anything else is refused: which runs form which
    arm is the experimental design, and guessing it would be the overclaiming
    this module exists to prevent.
    """
    if isinstance(run_ids, Mapping):
        keys = set(run_ids)
        if keys != set(ARMS):
            raise ComparisonRefused(
                REFUSAL_AMBIGUOUS_ARMS,
                "mapping form needs exactly the keys baseline and candidate",
            )
        arms = {arm: _id_list(run_ids[arm], arm) for arm in ARMS}
    else:
        ids = _id_list(run_ids, "run_ids")
        if len(ids) != 2:
            raise ComparisonRefused(
                REFUSAL_AMBIGUOUS_ARMS,
                "pass exactly two run ids [baseline, candidate], or a mapping "
                "{'baseline': [...], 'candidate': [...]} for replicate arms",
            )
        arms = {"baseline": [ids[0]], "candidate": [ids[1]]}

    for arm, ids in arms.items():
        if not ids:
            raise ComparisonRefused(REFUSAL_EMPTY_ARM, f"the {arm} arm has no runs")
    seen = {arm: set() for arm in ARMS}
    for arm, ids in arms.items():
        for run_id in ids:
            if run_id in seen[arm]:
                raise ComparisonRefused(
                    REFUSAL_DUPLICATE_RUN,
                    f"{run_id} appears twice in the {arm} arm; a run is one observation",
                )
            seen[arm].add(run_id)
    overlap = seen["baseline"] & seen["candidate"]
    if overlap:
        raise ComparisonRefused(
            REFUSAL_DUPLICATE_RUN,
            f"runs {sorted(overlap)} are in both arms; a run cannot be compared with itself",
        )
    return arms


def resolve_run_dir(run_id: str, runs_root: str | Path | None = None) -> Path:
    """Find a run directory by id: a path, ``root/<id>``, or ``root/*/<id>``."""
    direct = Path(run_id)
    if direct.is_dir():
        return direct.resolve()
    if runs_root is not None:
        root = Path(runs_root)
        if (root / run_id).is_dir():
            return (root / run_id).resolve()
        if root.is_dir():
            matches = [
                task_dir / run_id
                for task_dir in sorted(root.iterdir())
                if task_dir.is_dir() and (task_dir / run_id).is_dir()
            ]
            if len(matches) == 1:
                return matches[0].resolve()
            if len(matches) > 1:
                raise ComparisonRefused(
                    REFUSAL_RUN_MISSING,
                    f"{run_id} matches {len(matches)} run directories under {root}; "
                    "pass the run directory itself",
                )
    where = f" under {runs_root}" if runs_root is not None else ""
    raise ComparisonRefused(
        REFUSAL_RUN_MISSING, f"no run directory for {run_id!r}{where}"
    )


def _read_events(run_dir: Path) -> list[dict]:
    events: list[dict] = []
    text = (run_dir / "events.jsonl").read_text(encoding="utf-8")
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if isinstance(record, dict):
            events.append(record)
    return events


def _metric_values(payload: Mapping[str, Any], metric: str, run_id: str) -> list[float]:
    value = payload.get(metric, _MISSING)
    if value is _MISSING:
        recorded = sorted(
            key for key, item in payload.items() if _is_number(item) or isinstance(item, list)
        )
        raise ComparisonRefused(
            REFUSAL_METRIC_MISSING,
            f"{run_id} records no {metric!r} in its sealed evaluation "
            f"(numeric fields: {recorded})",
        )
    if isinstance(value, list):
        if not value:
            raise ComparisonRefused(
                REFUSAL_METRIC_NOT_NUMERIC,
                f"{run_id}.{metric} is an empty list: it records no observations",
            )
        if not all(_is_number(item) for item in value):
            raise ComparisonRefused(
                REFUSAL_METRIC_NOT_NUMERIC,
                f"{run_id}.{metric} must be a list of finite numbers",
            )
        return [float(item) for item in value]
    if not _is_number(value):
        raise ComparisonRefused(
            REFUSAL_METRIC_NOT_NUMERIC,
            f"{run_id}.{metric} must be a finite number or a list of them",
        )
    return [float(value)]


def _load_arm_run(
    run_id: str,
    *,
    metric: str,
    runs_root: str | Path | None,
    key: bytes | None,
    public_key: Any,
    trust_store: Any,
    task_dir: str | Path | None,
    allow_unsigned: bool,
) -> dict[str, Any]:
    run_dir = resolve_run_dir(run_id, runs_root)
    missing = [name for name in _REQUIRED_FILES if not (run_dir / name).is_file()]
    if missing:
        raise ComparisonRefused(
            REFUSAL_NOT_A_RUN,
            f"{run_dir} is not a run envelope: missing {', '.join(missing)}",
        )
    try:
        manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
        receipt = json.loads((run_dir / "receipt.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ComparisonRefused(
            REFUSAL_NOT_A_RUN, f"{run_dir}: unreadable envelope metadata ({exc})"
        ) from exc
    if not isinstance(manifest, dict) or not isinstance(receipt, dict):
        raise ComparisonRefused(REFUSAL_NOT_A_RUN, f"{run_dir}: envelope is not an object")

    report = verify_run(
        run_dir,
        key=key,
        public_key=public_key,
        trust_store=trust_store,
        task_dir=task_dir,
    )
    if not report.ok:
        raise ComparisonRefused(
            REFUSAL_RECEIPT_UNVERIFIED,
            f"{run_dir.name}: {'; '.join(report.errors) or 'envelope does not verify'}",
        )
    if report.trust == "chain-only" and not allow_unsigned:
        raise ComparisonRefused(
            REFUSAL_RECEIPT_UNSIGNED,
            f"{run_dir.name}: the hash chain verifies but no signature was checked "
            "(pass a verification key, or allow_unsigned=True to accept an unsigned run)",
        )

    events = _read_events(run_dir)
    evaluations = [
        event.get("payload") or {}
        for event in events
        if event.get("type") == "sealed_evaluation"
    ]
    refusals = [
        event.get("payload") or {}
        for event in events
        if event.get("type") == "evaluator_refused"
    ]
    if not evaluations:
        reason = refusals[-1].get("reason") if refusals else None
        detail = (
            f"{run_dir.name}: the evaluator refused a score ({reason}), so there is "
            "no number to compare"
            if reason
            else f"{run_dir.name}: no sealed_evaluation event"
        )
        raise ComparisonRefused(REFUSAL_METRIC_MISSING, detail)

    payload = evaluations[-1]
    block = payload.get("convergence")
    refusal = convergence_refusal(block)
    if refusal == REFUSAL_UNCONVERGED_SWEEP:
        raise ComparisonRefused(
            refusal,
            f"{run_dir.name}: its convergence block reports converged=false "
            f"(residual {block.get('residual')!r} after {block.get('iterations')!r} "
            "iterations), so its number is a refusal, not a sample",
        )
    if refusal == REFUSAL_CONVERGENCE_BLOCK_INVALID:
        raise ComparisonRefused(
            refusal, f"{run_dir.name}: malformed convergence block; no delta can rest on it"
        )

    values = _metric_values(payload, metric, run_dir.name)
    receipt_bytes = (run_dir / "receipt.json").read_bytes()
    return {
        "run_id": run_dir.name,
        "task_id": manifest.get("task_id"),
        "run_schema": manifest.get("run_schema"),
        "manifest_sha256": receipt.get("manifest_sha256"),
        "receipt_sha256": sha256_hex(receipt_bytes),
        "receipt_head": receipt.get("head_hash"),
        "scheme": receipt.get("scheme"),
        "trust": report.trust,
        "converged": None if block is None else bool(block.get("converged")),
        "observations": len(values),
        "mean": math.fsum(values) / len(values),
        "values": values,
    }


def _percentile(sorted_values: Sequence[float], q: float) -> float:
    """Linear-interpolation percentile (the numpy/type-7 default)."""
    n = len(sorted_values)
    if n == 1:
        return sorted_values[0]
    position = (n - 1) * q
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return sorted_values[int(position)]
    gap = sorted_values[upper] - sorted_values[lower]
    return sorted_values[lower] + gap * (position - lower)


def _check_bootstrap(level: float, resamples: int, method: str = DEFAULT_METHOD) -> None:
    if not isinstance(level, (int, float)) or isinstance(level, bool) or not 0 < level < 1:
        raise ComparisonRefused(
            REFUSAL_INVALID_BOOTSTRAP, f"level must be between 0 and 1, got {level!r}"
        )
    if (
        not isinstance(resamples, int)
        or isinstance(resamples, bool)
        or not MIN_RESAMPLES <= resamples <= MAX_RESAMPLES
    ):
        raise ComparisonRefused(
            REFUSAL_INVALID_BOOTSTRAP,
            f"resamples must be an integer in [{MIN_RESAMPLES}, {MAX_RESAMPLES}], "
            f"got {resamples!r}",
        )
    if method not in METHODS:
        raise ComparisonRefused(
            REFUSAL_INVALID_BOOTSTRAP,
            f"method must be one of {', '.join(METHODS)}, got {method!r}",
        )


def _mean_variance(values: Sequence[float]) -> tuple[float, float]:
    size = len(values)
    mean = math.fsum(values) / size
    if size < 2:
        return mean, 0.0
    return mean, math.fsum((value - mean) ** 2 for value in values) / (size - 1)


def _welch_standard_error(baseline: Sequence[float], candidate: Sequence[float]) -> float:
    _, baseline_variance = _mean_variance(baseline)
    _, candidate_variance = _mean_variance(candidate)
    return math.sqrt(
        baseline_variance / len(baseline) + candidate_variance / len(candidate)
    )


def bootstrap_interval(
    baseline: Sequence[float],
    candidate: Sequence[float],
    *,
    level: float = DEFAULT_LEVEL,
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = DEFAULT_SEED,
    paired: bool = False,
    method: str = DEFAULT_METHOD,
) -> dict[str, float]:
    """Bootstrap interval for ``mean(candidate) - mean(baseline)``.

    ``method="studentized"`` (the default) is the bootstrap-t: each resample's
    discrepancy is divided by its own standard error, which keeps the interval
    near its nominal coverage on the small samples a run usually holds (the
    plain percentile method undercovers there -- about 90% at twelve
    observations per arm against a nominal 95%). ``method="percentile"`` is
    offered because it is the interval most readers recognise.

    Deterministic in ``seed``: the same arguments give the same interval on
    every run, so the record's own numbers can be re-derived by a third party.
    """
    _check_bootstrap(level, resamples, method)
    if paired and len(baseline) != len(candidate):
        raise ComparisonRefused(
            REFUSAL_UNPAIRED_DESIGN,
            f"paired resampling needs equal counts, got {len(baseline)} and "
            f"{len(candidate)}",
        )
    tail = (1.0 - level) / 2.0
    rng = random.Random(seed)

    if paired:
        differences = [c - b for b, c in zip(baseline, candidate)]
        size = len(differences)
        estimate = math.fsum(differences) / size
        standard_error = (
            math.sqrt(_mean_variance(differences)[1] / size) if size > 1 else 0.0
        )
        resampled: list[float] = []
        pivots: list[float] = []
        for _ in range(resamples):
            drawn = rng.choices(differences, k=size)
            resampled.append(math.fsum(drawn) / size)
            if standard_error > 0:
                drawn_error = math.sqrt(_mean_variance(drawn)[1] / size)
                if drawn_error > 0:
                    pivots.append((resampled[-1] - estimate) / drawn_error)
    else:
        size_baseline, size_candidate = len(baseline), len(candidate)
        estimate = (
            math.fsum(candidate) / size_candidate - math.fsum(baseline) / size_baseline
        )
        standard_error = _welch_standard_error(baseline, candidate)
        resampled = []
        pivots = []
        for _ in range(resamples):
            drawn_baseline = rng.choices(baseline, k=size_baseline)
            drawn_candidate = rng.choices(candidate, k=size_candidate)
            difference = (
                math.fsum(drawn_candidate) / size_candidate
                - math.fsum(drawn_baseline) / size_baseline
            )
            resampled.append(difference)
            if standard_error > 0:
                drawn_error = _welch_standard_error(drawn_baseline, drawn_candidate)
                if drawn_error > 0:
                    pivots.append((difference - estimate) / drawn_error)

    if method == "studentized" and standard_error > 0 and pivots:
        pivots.sort()
        return {
            "low": estimate - _percentile(pivots, 1.0 - tail) * standard_error,
            "high": estimate - _percentile(pivots, tail) * standard_error,
        }
    if not resampled:
        raise ComparisonRefused(
            REFUSAL_INVALID_BOOTSTRAP, "no resample carried any variation"
        )
    resampled.sort()
    return {
        "low": _percentile(resampled, tail),
        "high": _percentile(resampled, 1.0 - tail),
    }


def compare(
    run_ids: Any,
    metric: str,
    *,
    runs_root: str | Path | None = None,
    level: float = DEFAULT_LEVEL,
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = DEFAULT_SEED,
    method: str = DEFAULT_METHOD,
    paired: bool = False,
    key: bytes | None = None,
    public_key: Any = None,
    trust_store: Any = None,
    task_dir: str | Path | None = None,
    allow_unsigned: bool = False,
    private_key: Any = None,
    out_dir: str | Path | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Compare two arms of runs on ``metric`` and return the comparison record.

    ``run_ids`` is ``[baseline_id, candidate_id]`` or
    ``{"baseline": [...], "candidate": [...]}`` (see :func:`split_arms`). Every
    run must verify before its number is read; a run that is missing, unsigned,
    tampered, without the metric, or flagged unconverged refuses the whole
    comparison with a named reason (see :class:`ComparisonRefused`).

    Pass ``private_key`` (an Ed25519 key or 32 raw bytes) with ``out_dir`` to
    sign the record into ``out_dir/comparison.json``; the signature is over the
    returned payload, in the ``labs/receipts`` Ed25519 format.
    """
    if not isinstance(metric, str) or not metric.strip():
        raise ComparisonRefused(REFUSAL_METRIC_MISSING, "metric must be a name")
    arms = split_arms(run_ids)
    _check_bootstrap(level, resamples, method)

    runs: dict[str, list[dict[str, Any]]] = {"baseline": [], "candidate": []}
    for arm in ARMS:
        for run_id in arms[arm]:
            runs[arm].append(
                _load_arm_run(
                    run_id,
                    metric=metric,
                    runs_root=runs_root,
                    key=key,
                    public_key=public_key,
                    trust_store=trust_store,
                    task_dir=task_dir,
                    allow_unsigned=allow_unsigned,
                )
            )

    baseline = [value for run in runs["baseline"] for value in run["values"]]
    candidate = [value for run in runs["candidate"] for value in run["values"]]
    for arm, values in (("baseline", baseline), ("candidate", candidate)):
        if len(values) < MIN_OBSERVATIONS:
            raise ComparisonRefused(
                REFUSAL_INSUFFICIENT_SAMPLES,
                f"the {arm} arm has {len(values)} observation(s); a bootstrap "
                f"interval needs at least {MIN_OBSERVATIONS} (several runs per arm, "
                "or a run that records per-observation values)",
            )
    if paired and len(baseline) != len(candidate):
        raise ComparisonRefused(
            REFUSAL_UNPAIRED_DESIGN,
            f"paired=True needs equal counts, got {len(baseline)} baseline and "
            f"{len(candidate)} candidate observations",
        )

    interval = bootstrap_interval(
        baseline,
        candidate,
        level=level,
        resamples=resamples,
        seed=seed,
        paired=paired,
        method=method,
    )
    baseline_mean = math.fsum(baseline) / len(baseline)
    candidate_mean = math.fsum(candidate) / len(candidate)
    delta = candidate_mean - baseline_mean

    record: dict[str, Any] = {
        "schema": COMPARISON_SCHEMA,
        "metric": metric,
        "design": "paired" if paired else "unpaired",
        "runs": runs,
        "statistic": {
            "name": "difference-of-means",
            "definition": "mean(candidate) - mean(baseline)",
            "value": delta,
            "baseline_mean": baseline_mean,
            "candidate_mean": candidate_mean,
            "sample_size": {"baseline": len(baseline), "candidate": len(candidate)},
        },
        "interval": {
            "method": method,
            "level": level,
            "resamples": resamples,
            "seed": seed,
            "low": interval["low"],
            "high": interval["high"],
            "contains_zero": interval["low"] <= 0.0 <= interval["high"],
        },
        "convergence": {
            "checked": True,
            "all_converged": all(
                run["converged"] is not False for arm in ARMS for run in runs[arm]
            ),
            "unconverged_runs": [
                run["run_id"]
                for arm in ARMS
                for run in runs[arm]
                if run["converged"] is False
            ],
        },
        "dirgha_science_version": __version__,
        "created_at": created_at or _now(),
    }

    if private_key is not None:
        if out_dir is None:
            raise ValueError("out_dir is required to write a signed comparison record")
        write_record(record, out_dir, private_key)
    return record


def write_record(
    record: Mapping[str, Any], out_dir: str | Path, private_key: Any
) -> dict[str, Any]:
    """Sign a comparison record into ``out_dir/comparison.json`` (Ed25519).

    Uses ``labs/receipts.sign_receipt`` — the same writer that signs research
    runs — so there is one receipt dialect, not two.
    """
    payload = {key: value for key, value in record.items() if key != "payload_sha256"}
    receipt = sign_receipt(payload, private_key)
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    (target / RECORD_NAME).write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return receipt


def load_record(path: str | Path) -> dict[str, Any]:
    """Read a signed comparison record from a file or a directory."""
    target = Path(path)
    if target.is_dir():
        target = target / RECORD_NAME
    return json.loads(target.read_text(encoding="utf-8"))


def verify_comparison(
    record: Any, *, public_key: Any = None
) -> dict[str, Any]:
    """Verify a signed comparison record and re-derive its interval.

    Checks the hash binding and Ed25519 signature (``public_key`` pins the key;
    otherwise the embedded key is used, which proves integrity but not
    authorship), then recomputes the interval from the values the record itself
    carries, so an interval that was edited after signing is caught even by a
    verifier that trusts the key.
    """
    if isinstance(record, (str, Path)):
        record = load_record(record)
    report: dict[str, Any] = {"ok": False, "reason": "unverified", "recomputed": {}}
    if not isinstance(record, Mapping):
        report["reason"] = "not a receipt object"
        return report
    if not verify_receipt(record, public_key=public_key):
        report["reason"] = "signature or payload hash invalid"
        return report
    payload = record.get("payload")
    if not isinstance(payload, Mapping) or payload.get("schema") != COMPARISON_SCHEMA:
        report["reason"] = f"not a {COMPARISON_SCHEMA} record"
        return report
    try:
        runs = payload["runs"]
        baseline = [value for run in runs["baseline"] for value in run["values"]]
        candidate = [value for run in runs["candidate"] for value in run["values"]]
        interval = payload["interval"]
        recomputed = bootstrap_interval(
            baseline,
            candidate,
            level=interval["level"],
            resamples=interval["resamples"],
            seed=interval["seed"],
            paired=payload.get("design") == "paired",
            method=interval.get("method", DEFAULT_METHOD),
        )
        baseline_mean = math.fsum(baseline) / len(baseline)
        candidate_mean = math.fsum(candidate) / len(candidate)
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        report["reason"] = f"malformed comparison payload: {exc}"
        return report

    delta = candidate_mean - baseline_mean
    report["recomputed"] = {
        "delta": delta,
        "low": recomputed["low"],
        "high": recomputed["high"],
    }
    matches = (
        math.isclose(delta, payload["statistic"]["value"], rel_tol=0, abs_tol=1e-12)
        and math.isclose(recomputed["low"], interval["low"], rel_tol=0, abs_tol=1e-12)
        and math.isclose(recomputed["high"], interval["high"], rel_tol=0, abs_tol=1e-12)
    )
    if not matches:
        report["reason"] = "interval does not re-derive from the recorded values"
        return report
    report["ok"] = True
    report["reason"] = "ok"
    report["metric"] = payload.get("metric")
    report["key_id"] = record.get("public_key")
    return report


def render(record: Mapping[str, Any]) -> str:
    """One line for a terminal: delta, interval, and both sample sizes."""
    statistic = record["statistic"]
    interval = record["interval"]
    return (
        f"{record['metric']}: delta {statistic['value']:+.4f} "
        f"[{interval['low']:+.4f}, {interval['high']:+.4f}] at "
        f"{interval['level']:.0%} "
        f"({interval['resamples']} resamples, seed {interval['seed']}, "
        f"n={statistic['sample_size']['baseline']}/{statistic['sample_size']['candidate']}, "
        f"{record['design']})"
    )


__all__ = [
    "COMPARISON_SCHEMA",
    "ComparisonRefused",
    "DEFAULT_LEVEL",
    "DEFAULT_RESAMPLES",
    "DEFAULT_SEED",
    "RECORD_NAME",
    "bootstrap_interval",
    "compare",
    "load_record",
    "render",
    "resolve_run_dir",
    "split_arms",
    "verify_comparison",
    "write_record",
]
