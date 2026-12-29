"""Typed robotics experiment DAG runner (``dirgha.robotics_dag/v1``).

Hashes a LeRobot Parquet/JSONL dataset, replays every episode, checks recorded
actions and per-episode metrics against the safety envelope and grasp-quality
thresholds, and writes a hash-chained ``dirgha.robotics_dag_result/v1``. A
checkpoint is promoted only when every upstream stage passed; ``verify_result``
recomputes every hash offline.
"""
from __future__ import annotations

import hashlib, json, math, re, struct
from pathlib import Path
from typing import Any

from .task import canonical_json, sha256_bytes

DAG_SCHEMA = "dirgha.robotics_dag/v1"
RESULT_SCHEMA = "dirgha.robotics_dag_result/v1"
STAGE_TYPES = ("dataset_hash", "episode_replay", "safety_envelope", "grasp_quality", "policy_promotion")
GENESIS = "0" * 64
ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
MAX_REPORTED_VIOLATIONS = 100
KNOWN_KEYS = {"schema", "id", "seeds", "dataset", "policy", "envelope", "thresholds", "stages"}

class RoboticsDagError(ValueError):
    """A named refusal: ``reason`` is a stable token, ``detail`` is for humans."""

    def __init__(self, reason: str, detail: str = "") -> None:
        super().__init__(detail or reason)
        self.reason = reason
        self.detail = detail or reason

def _finite(value: Any) -> bool:
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(float(value))

def _int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)

def _nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())

def validate_dag(spec: Any) -> list[str]:
    """Return every structural error in a robotics DAG spec (empty means valid)."""
    if not isinstance(spec, dict):
        return ["spec must be a JSON object"]
    errors: list[str] = []
    unknown = sorted(set(spec) - KNOWN_KEYS)
    if unknown:
        errors.append("unknown field(s): " + ", ".join(unknown))
    if spec.get("schema") != DAG_SCHEMA:
        errors.append(f"schema must be {DAG_SCHEMA!r}")
    if not isinstance(spec.get("id"), str) or not ID_PATTERN.match(spec["id"]):
        errors.append("id must match [A-Za-z0-9][A-Za-z0-9._-]*")
    seeds = spec.get("seeds")
    if not isinstance(seeds, list) or not seeds or not all(_int(s) for s in seeds):
        errors.append("seeds must be a non-empty list of integers")
    dataset = spec.get("dataset")
    if not isinstance(dataset, dict) or set(dataset) - {"path", "format"} or not _nonempty_str(dataset.get("path")):
        errors.append("dataset must have a non-empty path and optional format")
    elif "format" in dataset and dataset["format"] not in ("lerobot", "jsonl", "parquet"):
        errors.append("dataset.format must be lerobot, jsonl or parquet")
    policy = spec.get("policy")
    if not isinstance(policy, dict) or set(policy) - {"checkpoint", "sha256"} or not _nonempty_str(policy.get("checkpoint")):
        errors.append("policy must have a non-empty checkpoint and optional sha256")
    elif "sha256" in policy and (not isinstance(policy["sha256"], str) or not SHA256_PATTERN.match(policy["sha256"])):
        errors.append("policy.sha256 must be 64 lowercase hex characters")
    envelope = spec.get("envelope")
    if not isinstance(envelope, dict) or set(envelope) != {"dof", "joint_limits", "max_torque_nm", "max_contact_force_n"}:
        errors.append("envelope must have exactly dof, joint_limits, max_torque_nm and max_contact_force_n")
    else:
        dof = envelope.get("dof")
        limits = envelope.get("joint_limits")
        if not _int(dof) or not 1 <= dof <= 64:
            errors.append("envelope.dof must be an integer between 1 and 64")
        if not isinstance(limits, list) or (_int(dof) and len(limits) != dof):
            errors.append("envelope.joint_limits must hold one [lo, hi] pair per DoF")
        else:
            for index, pair in enumerate(limits):
                if not isinstance(pair, list) or len(pair) != 2 or not all(_finite(v) for v in pair) or pair[0] > pair[1]:
                    errors.append(f"envelope.joint_limits[{index}] must be [lo, hi] finite with lo <= hi")
        for key in ("max_torque_nm", "max_contact_force_n"):
            if not _finite(envelope.get(key)) or float(envelope[key]) <= 0.0:
                errors.append(f"envelope.{key} must be a positive finite number")
    thresholds = spec.get("thresholds")
    if not isinstance(thresholds, dict) or set(thresholds) != {"min_success_rate", "min_grasp_quality", "max_safety_violations"}:
        errors.append("thresholds must have exactly min_success_rate, min_grasp_quality and max_safety_violations")
    else:
        rate = thresholds.get("min_success_rate")
        if not _finite(rate) or not 0.0 <= float(rate) <= 1.0:
            errors.append("thresholds.min_success_rate must be between 0 and 1")
        if not _finite(thresholds.get("min_grasp_quality")):
            errors.append("thresholds.min_grasp_quality must be a finite number")
        worst = thresholds.get("max_safety_violations")
        if not _int(worst) or worst < 0:
            errors.append("thresholds.max_safety_violations must be a non-negative integer")
    stages = spec.get("stages")
    if not isinstance(stages, list) or not stages:
        errors.append("stages must be a non-empty list")
        return errors
    seen: dict[str, dict] = {}
    for index, stage in enumerate(stages):
        if not isinstance(stage, dict) or set(stage) - {"id", "type", "needs"}:
            errors.append(f"stages[{index}] must have id, type and optional needs")
            continue
        stage_id = stage.get("id")
        if not isinstance(stage_id, str) or not ID_PATTERN.match(stage_id):
            errors.append(f"stages[{index}].id must match [A-Za-z0-9][A-Za-z0-9._-]*")
            continue
        if stage_id in seen:
            errors.append(f"duplicate stage id {stage_id!r}")
            continue
        if stage.get("type") not in STAGE_TYPES:
            errors.append(f"stages[{index}].type must be one of {', '.join(STAGE_TYPES)}")
        needs = stage.get("needs", [])
        if not isinstance(needs, list) or not all(isinstance(n, str) for n in needs):
            errors.append(f"stages[{index}].needs must be a list of stage ids")
            needs = []
        seen[stage_id] = {"id": stage_id, "type": stage.get("type"), "needs": needs}
    for stage_id, stage in seen.items():
        for need in stage["needs"]:
            if need not in seen:
                errors.append(f"stage {stage_id!r} needs unknown stage {need!r}")
    if not errors and len(seen) == len(stages):
        try:
            topological_order(stages)
        except RoboticsDagError as exc:
            errors.append(exc.detail)
        else:
            promotion_ids = [sid for sid, stage in seen.items() if stage["type"] == "policy_promotion"]
            if len(promotion_ids) == 1:
                promotion_id = promotion_ids[0]
                ancestors: set[str] = set()
                stack = list(seen[promotion_id]["needs"])
                while stack:
                    current = stack.pop()
                    if current in ancestors or current not in seen:
                        continue
                    ancestors.add(current)
                    stack.extend(seen[current]["needs"])
                missing = sorted(sid for sid in seen if sid != promotion_id and sid not in ancestors)
                if missing:
                    errors.append(
                        "policy_promotion must depend on every other stage; missing dependency on "
                        + ", ".join(missing)
                    )
    types = [s["type"] for s in seen.values()]
    for stage_type in STAGE_TYPES:
        if types.count(stage_type) != 1:
            errors.append(f"stages must contain exactly one {stage_type} stage")
    return errors

def topological_order(stages: list[dict]) -> list[dict]:
    """Stable topological order of stage objects; raises on a cycle."""
    by_id = {stage["id"]: stage for stage in stages}
    pending = {stage["id"]: set(stage.get("needs", [])) for stage in stages}
    order: list[dict] = []
    while pending:
        ready = [stage["id"] for stage in stages if stage["id"] in pending and not pending[stage["id"]]]
        if not ready:
            raise RoboticsDagError("stage_cycle", "stages form a cycle: " + ", ".join(sorted(pending)))
        chosen = ready[0]
        order.append(by_id[chosen])
        del pending[chosen]
        for needs in pending.values():
            needs.discard(chosen)
    return order

def load_dag(path: str | Path) -> dict:
    try:
        spec = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise RoboticsDagError("dag_unreadable", f"{path}: {exc}") from exc
    except ValueError as exc:
        raise RoboticsDagError("dag_invalid", f"{path}: {exc}") from exc
    errors = validate_dag(spec)
    if errors:
        raise RoboticsDagError("dag_invalid", "; ".join(errors))
    return spec

def _read_rows(path: Path) -> list[dict]:
    if path.suffix == ".jsonl":
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise RoboticsDagError("dataset_unreadable", f"{path}: {exc}") from exc
        rows = []
        for number, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError as exc:
                raise RoboticsDagError("dataset_invalid_jsonl", f"{path}:{number}: {exc}") from exc
            if not isinstance(row, dict):
                raise RoboticsDagError("dataset_schema_invalid", f"{path}:{number}: row is not an object")
            rows.append(row)
        return rows
    try:
        import pyarrow.parquet as pq  # type: ignore
    except ImportError as exc:
        raise RoboticsDagError("parquet_backend_missing", "reading Parquet needs pyarrow; install pyarrow or export JSONL") from exc
    try:
        return [dict(row) for row in pq.read_table(path).to_pylist()]
    except Exception as exc:  # noqa: BLE001 - a corrupt Parquet file is a named refusal, never a traceback
        raise RoboticsDagError("dataset_invalid_parquet", f"{path}: {type(exc).__name__}: {exc}") from exc

def _vector(value: Any, label: str) -> list[float]:
    if not isinstance(value, (list, tuple)) or not value:
        raise RoboticsDagError("dataset_schema_invalid", f"{label} must be a non-empty list of numbers")
    if not all(_finite(item) for item in value):
        raise RoboticsDagError("dataset_schema_invalid", f"{label} must hold finite numbers")
    return [float(item) for item in value]

def load_episodes(dataset_dir: str | Path) -> list[dict]:
    """Read every episode's (state, action) frames from a LeRobot Parquet/JSONL tree."""
    root = Path(dataset_dir)
    if not root.is_dir():
        raise RoboticsDagError("dataset_missing", f"dataset directory not found: {root}")
    files = sorted(
        path for path in root.rglob("*")
        if path.is_file() and path.suffix in (".jsonl", ".parquet") and "meta" not in path.relative_to(root).parts
    )
    if not files:
        raise RoboticsDagError("dataset_empty", f"no .jsonl or .parquet episode files under {root}")
    frames: dict[int, dict[int, dict]] = {}
    for path in files:
        for number, row in enumerate(_read_rows(path), 1):
            episode = row.get("episode_index", row.get("episode"))
            frame = row.get("frame_index", row.get("frame"))
            if not _int(episode) or not _int(frame):
                raise RoboticsDagError("dataset_schema_invalid", f"{path}: row {number} lacks integer episode_index/frame_index")
            state = _vector(row.get("observation.state"), f"{path.name}:row {number}: observation.state")
            action = _vector(row.get("action"), f"{path.name}:row {number}: action")
            bucket = frames.setdefault(episode, {})
            if frame in bucket:
                raise RoboticsDagError("dataset_duplicate_frame", f"{path.name}: episode {episode} frame {frame} appears twice")
            bucket[frame] = {"frame": frame, "state": state, "action": action}
    if not frames:
        raise RoboticsDagError("dataset_empty", f"dataset under {root} holds no episode frames")
    episodes: list[dict] = []
    for episode in sorted(frames):
        ordered = frames[episode]
        indices = sorted(ordered)
        # LeRobot v3 numbers frame_index across the whole dataset, so an
        # episode's frames are a contiguous run starting at its first index.
        if indices != list(range(indices[0], indices[0] + len(indices))):
            raise RoboticsDagError("episode_frames_non_contiguous", f"episode {episode} frames are not contiguous: {indices[0]}..{indices[-1]}")
        episodes.append({"episode": episode, "frames": [ordered[index] for index in indices]})
    return episodes

def hash_dataset(dataset_dir: str | Path, episodes: list[dict]) -> dict:
    """Hash the dataset tree and its canonical episode content."""
    root = Path(dataset_dir)
    entries = []
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        data = path.read_bytes()
        entries.append({"path": path.relative_to(root).as_posix(), "sha256": sha256_bytes(data), "size": len(data)})
    content = [{"episode": ep["episode"], "frames": ep["frames"]} for ep in episodes]
    return {
        "files": len(entries),
        "episodes": len(episodes),
        "frames": sum(len(ep["frames"]) for ep in episodes),
        "dataset_sha256": sha256_bytes(canonical_json(entries)),
        "content_sha256": sha256_bytes(canonical_json(content)),
    }

def episode_trace(frames: list[dict]) -> str:
    """Rolling SHA-256 over float32le(state || action) for every frame."""
    digest = hashlib.sha256()
    for frame in frames:
        for value in list(frame["state"]) + list(frame["action"]):
            try:
                digest.update(struct.pack("<f", float(value)))
            except (OverflowError, struct.error) as exc:
                raise RoboticsDagError("dataset_value_out_of_float32", f"{value!r} is not a float32") from exc
    return digest.hexdigest()

def replay_episodes(episodes: list[dict], dof: int, stored_traces: dict | None = None) -> dict:
    """Recompute each episode's trace and compare it with the stored trace."""
    traces: dict[str, str] = {}
    mismatches: list[str] = []
    total = 0
    for ep in episodes:
        episode = ep["episode"]
        for frame in ep["frames"]:
            total += 1
            if len(frame["state"]) != dof or len(frame["action"]) != dof:
                mismatches.append(f"shape:{episode}:{frame['frame']}")
        try:
            first = episode_trace(ep["frames"])
            second = episode_trace(ep["frames"])
        except RoboticsDagError as exc:
            mismatches.append(f"value:{episode}:{exc.reason}")
            continue
        traces[str(episode)] = first
        if first != second:
            mismatches.append(f"nondeterministic:{episode}")
        stored = (stored_traces or {}).get(str(episode))
        if stored is not None and stored != first:
            mismatches.append(f"trace_mismatch:{episode}")
    return {
        "episodes": len(episodes),
        "frames": total,
        "traces": traces,
        "mismatches": mismatches[:MAX_REPORTED_VIOLATIONS],
        "trace_matches": not mismatches,
        "deterministic": not any(m.startswith("nondeterministic:") for m in mismatches),
    }

def check_safety(episodes: list[dict], envelope: dict, metrics_by_episode: dict[int, dict], max_violations: int) -> dict:
    """Check recorded actions and per-episode torque/contact metrics against the envelope."""
    dof = int(envelope["dof"])
    limits = envelope["joint_limits"]
    violations: list[str] = []
    count = 0

    def flag(reason: str) -> None:
        nonlocal count
        count += 1
        if len(violations) < MAX_REPORTED_VIOLATIONS:
            violations.append(reason)

    for ep in episodes:
        episode = ep["episode"]
        for frame in ep["frames"]:
            action = frame["action"]
            if len(action) != dof or len(frame["state"]) != dof:
                flag(f"shape:{episode}:{frame['frame']}")
                continue
            for index, value in enumerate(action):
                if not math.isfinite(value):
                    flag(f"non_finite:{episode}:{frame['frame']}:{index}")
                elif not float(limits[index][0]) <= value <= float(limits[index][1]):
                    flag(f"joint_limit:{episode}:{frame['frame']}:{index}")
        entry = metrics_by_episode.get(episode)
        if entry is None:
            flag(f"metrics_missing:{episode}")
            continue
        for field, ceiling, prefix in (
            ("max_torque_nm", envelope["max_torque_nm"], "torque"),
            ("max_contact_force_n", envelope["max_contact_force_n"], "contact"),
        ):
            value = entry.get(field)
            if not _finite(value):
                flag(f"{prefix}_unverifiable:{episode}")
            elif float(value) > float(ceiling):
                flag(f"{prefix}_exceeded:{episode}:{float(value):.3f}>{float(ceiling):.3f}")
    return {"violations": violations, "violation_count": count, "passed": count <= max_violations}

def check_grasp(metrics: dict, episode_ids: list[int], thresholds: dict) -> dict:
    """Compute success rate and worst-episode grasp quality against the thresholds."""
    entries = metrics.get("episodes")
    if not isinstance(entries, list):
        raise RoboticsDagError("metrics_invalid", "metrics.json must hold an episodes list")
    by_episode: dict[int, dict] = {}
    for entry in entries:
        if not isinstance(entry, dict) or not _int(entry.get("episode")):
            raise RoboticsDagError("metrics_invalid", "every metrics entry needs an integer episode")
        by_episode[entry["episode"]] = entry
    if not episode_ids:
        raise RoboticsDagError("dataset_empty", "dataset has no episodes to score")
    missing = [episode for episode in episode_ids if episode not in by_episode]
    if missing:
        raise RoboticsDagError("metrics_incomplete", "metrics.json has no entry for episode(s): " + ", ".join(map(str, missing)))
    successes = 0
    qualities: list[float] = []
    for episode in episode_ids:
        entry = by_episode[episode]
        if not isinstance(entry.get("success"), bool):
            raise RoboticsDagError("metrics_invalid", f"episode {episode} success must be a boolean")
        quality = entry.get("grasp_quality")
        if not _finite(quality):
            raise RoboticsDagError("metrics_invalid", f"episode {episode} grasp_quality must be a finite number")
        successes += int(entry["success"])
        qualities.append(float(quality))
    success_rate = successes / len(episode_ids)
    worst = min(qualities)
    return {
        "success_rate": success_rate,
        "min_grasp_quality": worst,
        "passed": success_rate >= float(thresholds["min_success_rate"]) and worst >= float(thresholds["min_grasp_quality"]),
    }

def _chain_event(seq: int, stage: dict, verdict: str, metrics: dict, prev_hash: str) -> dict:
    event = {"seq": seq, "stage": stage["id"], "type": stage["type"], "verdict": verdict, "metrics": metrics, "prev_hash": prev_hash}
    event["hash"] = sha256_bytes(canonical_json(event))
    return event

def _promotion_reasons(events: list[dict], thresholds: dict, declared_sha: str | None, observed_sha: Any) -> list[str]:
    reasons: list[str] = []
    for prior in events:
        if prior["verdict"] != "fail":
            continue
        if prior["type"] == "episode_replay":
            reasons.append("trace_mismatch")
        elif prior["type"] == "safety_envelope":
            reasons.append("safety_violations_exceeded")
        elif prior["type"] == "grasp_quality":
            if prior["metrics"]["success_rate"] < float(thresholds["min_success_rate"]):
                reasons.append("success_rate_below_threshold")
            if prior["metrics"]["min_grasp_quality"] < float(thresholds["min_grasp_quality"]):
                reasons.append("grasp_quality_below_threshold")
        else:
            reasons.append(f"stage_failed:{prior['type']}")
    if declared_sha is not None and (not isinstance(observed_sha, str) or observed_sha != declared_sha):
        reasons.append("policy_sha256_mismatch")
    return sorted(set(reasons))

def run_dag(dag_path: str | Path, inputs_dir: str | Path, out_dir: str | Path) -> dict:
    spec = load_dag(dag_path)
    inputs = Path(inputs_dir)
    if not inputs.is_dir():
        raise RoboticsDagError("inputs_missing", f"inputs directory not found: {inputs}")
    dataset_path = Path(spec["dataset"]["path"])
    if not dataset_path.is_absolute():
        dataset_path = inputs / dataset_path
    episodes = load_episodes(dataset_path)
    metrics_path = inputs / "metrics.json"
    if not metrics_path.is_file():
        raise RoboticsDagError("metrics_missing", f"no metrics.json in {inputs}")
    try:
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise RoboticsDagError("metrics_invalid", f"{metrics_path}: {exc}") from exc
    if not isinstance(metrics, dict):
        raise RoboticsDagError("metrics_invalid", "metrics.json must be a JSON object")
    entries = metrics.get("episodes") if isinstance(metrics.get("episodes"), list) else []
    metrics_by_episode = {e["episode"]: e for e in entries if isinstance(e, dict) and _int(e.get("episode"))}
    episode_ids = [ep["episode"] for ep in episodes]
    envelope, thresholds = spec["envelope"], spec["thresholds"]
    stored_traces = metrics.get("traces") if isinstance(metrics.get("traces"), dict) else None
    declared_sha, observed_sha = spec["policy"].get("sha256"), metrics.get("policy_sha256")

    events: list[dict] = []
    prev_hash = GENESIS
    stage_results: dict[str, dict] = {}
    for seq, stage in enumerate(topological_order(spec["stages"]), 1):
        kind = stage["type"]
        if kind == "dataset_hash":
            result, verdict = hash_dataset(dataset_path, episodes), "pass"
        elif kind == "episode_replay":
            result = replay_episodes(episodes, int(envelope["dof"]), stored_traces)
            verdict = "pass" if result["trace_matches"] and result["deterministic"] else "fail"
        elif kind == "safety_envelope":
            result = check_safety(episodes, envelope, metrics_by_episode, int(thresholds["max_safety_violations"]))
            verdict = "pass" if result["passed"] else "fail"
        elif kind == "grasp_quality":
            result = check_grasp(metrics, episode_ids, thresholds)
            verdict = "pass" if result["passed"] else "fail"
        else:
            reasons = _promotion_reasons(events, thresholds, declared_sha, observed_sha)
            verdict = "promote" if not reasons else "block"
            result = {"verdict": verdict, "reasons": reasons, "checkpoint": spec["policy"]["checkpoint"], "policy_sha256": observed_sha}
        stage_results[stage["id"]] = result
        event = _chain_event(seq, stage, verdict, result, prev_hash)
        events.append(event)
        prev_hash = event["hash"]

    promotion = next(event["metrics"] for event in events if event["type"] == "policy_promotion")
    dataset_stage = next(s["id"] for s in spec["stages"] if s["type"] == "dataset_hash")
    result_doc = {
        "schema": RESULT_SCHEMA,
        "dag_id": spec["id"],
        "dag_sha256": sha256_bytes(canonical_json(spec)),
        "seeds": list(spec["seeds"]),
        "dataset": stage_results[dataset_stage],
        "policy": {"checkpoint": spec["policy"]["checkpoint"], "declared_sha256": declared_sha, "observed_sha256": observed_sha},
        "thresholds": thresholds,
        "events": events,
        "head_hash": events[-1]["hash"],
        "promotion": promotion,
    }
    result_doc["result_sha256"] = sha256_bytes(canonical_json(result_doc))
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "result.json").write_text(json.dumps(result_doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result_doc

def verify_result(run_dir: str | Path) -> dict:
    path = Path(run_dir) / "result.json"
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return {"ok": False, "errors": [f"result_unreadable: {exc}"], "promotion": None}
    if not isinstance(doc, dict) or doc.get("schema") != RESULT_SCHEMA:
        return {"ok": False, "errors": ["schema mismatch"], "promotion": None}
    errors: list[str] = []
    events = doc.get("events")
    if not isinstance(events, list) or not events:
        errors.append("events missing")
    else:
        prev_hash = GENESIS
        for index, event in enumerate(events, 1):
            if not isinstance(event, dict):
                errors.append(f"event {index} is not an object")
                break
            if event.get("seq") != index:
                errors.append(f"event {index} has seq {event.get('seq')}")
            if event.get("prev_hash") != prev_hash:
                errors.append(f"event {index} prev_hash mismatch")
            if event.get("hash") != sha256_bytes(canonical_json({k: v for k, v in event.items() if k != "hash"})):
                errors.append(f"event {index} hash mismatch")
            prev_hash = event.get("hash") if isinstance(event.get("hash"), str) else ""
        if events and doc.get("head_hash") != events[-1].get("hash"):
            errors.append("head_hash mismatch")
    body = {k: v for k, v in doc.items() if k != "result_sha256"}
    if doc.get("result_sha256") != sha256_bytes(canonical_json(body)):
        errors.append("result_sha256 mismatch")
    return {"ok": not errors, "errors": errors, "promotion": doc.get("promotion"), "dag_id": doc.get("dag_id")}
