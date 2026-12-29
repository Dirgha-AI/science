# Robotics experiment DAGs

A robotics experiment is a typed DAG (`dirgha.robotics_dag/v1`) that pins the
seeds, dataset, policy checkpoint, robot safety envelope and promotion
thresholds. `dirgha-science robotics run` executes it and writes a hash-chained
result (`dirgha.robotics_dag_result/v1`); `dirgha-science robotics verify`
recomputes every hash offline. The runner is deterministic, needs no GPU and
makes no model call: two runs over the same inputs produce the same
`result_sha256`.

## DAG spec

Top-level keys: `schema` (`dirgha.robotics_dag/v1`), `id`, `seeds` (non-empty
integer list), `dataset` (`path`,
optional `format`: `lerobot` | `jsonl` | `parquet`), `policy` (`checkpoint`,
optional `sha256`), `envelope` (`dof`, `joint_limits` with one `[lo, hi]` pair
per DoF — 27 for DEX ARM 01 — `max_torque_nm`, `max_contact_force_n`),
`thresholds` (`min_success_rate`, `min_grasp_quality`,
`max_safety_violations`) and `stages`.

A stage is `{"id": "...", "type": "...", "needs": [...]}`; types are
`dataset_hash`, `episode_replay`, `safety_envelope`, `grasp_quality` and
`policy_promotion`, each appearing exactly once. `needs` edges must reference
declared stages and form no cycle. `policy_promotion` must transitively depend
on every other stage, so it cannot run before the checks it gates. Unknown keys
are refused rather than ignored.

## Stages

- `dataset_hash` — hashes every file in the dataset tree (`dataset_sha256`) and
  the canonical episode content (`content_sha256`). Reads LeRobot v3 Parquet
  (`data/**/*.parquet` via `pyarrow`; a missing `pyarrow` is
  `parquet_backend_missing`, never a silent skip; a corrupt file is
  `dataset_invalid_parquet`) and JSONL (`episode_index` / `frame_index`,
  `observation.state`, `action`; a blank file is `dataset_empty`). A one-byte
  file change moves both hashes.
- `episode_replay` — recomputes each episode's rolling SHA-256 over
  `float32le(state || action)` and compares it with `metrics.json` `traces`.
  Shape mismatches, non-finite values and stored-trace mismatches fail the stage
  (`trace_mismatch`).
- `safety_envelope` — checks every recorded action against
  `envelope.joint_limits` and every episode's `max_torque_nm` /
  `max_contact_force_n` against the ceilings. A missing metric is a violation
  (`torque_unverifiable`, `contact_unverifiable`), not a pass.
- `grasp_quality` — computes success rate and worst-episode `grasp_quality`
  across every dataset episode; missing metrics are `metrics_incomplete`.
- `policy_promotion` — `promote` only when every upstream stage passed and the
  observed `policy_sha256` matches the declared one; otherwise `block` with
  sorted reasons (`trace_mismatch`, `safety_violations_exceeded`,
  `success_rate_below_threshold`, `grasp_quality_below_threshold`,
  `policy_sha256_mismatch`).

## Inputs and CLI

`--inputs <dir>` holds the dataset directory named by `dataset.path` and
`metrics.json` (`policy_sha256`, optional `traces`, and one `episodes` entry per
episode with `success`, `grasp_quality`, `max_torque_nm`,
`max_contact_force_n`).

```bash
dirgha-science robotics run --dag dag.json --inputs inputs/ --out runs/grasp
dirgha-science robotics verify runs/grasp
```

`run` exits 0 when promoted, 1 when blocked, 2 for an invalid DAG, missing
dataset or malformed metrics. `verify` exits 0 when the event chain and
`result_sha256` recompute, 1 otherwise. `result.json` holds the hash-chained
`events`, `head_hash`, `promotion` and `result_sha256`.
