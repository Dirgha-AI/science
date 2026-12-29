import contextlib
import hashlib
import io
import json
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dirgha_science.cli import main
from dirgha_science.robotics import RoboticsDagError, load_episodes, replay_episodes, run_dag, validate_dag, verify_result

DIGEST = "a" * 64

def trace(frames):
    """Independent implementation of the episode trace pinned by the runner."""
    digest = hashlib.sha256()
    for state, action in frames:
        for value in list(state) + list(action):
            digest.update(struct.pack("<f", float(value)))
    return digest.hexdigest()

def dag(**overrides):
    spec = {
        "schema": "dirgha.robotics_dag/v1",
        "id": "dex-arm-01-grasp-suite",
        "seeds": [23],
        "dataset": {"path": "dataset", "format": "lerobot"},
        "policy": {"checkpoint": "salik/dex-arm-01-act", "sha256": DIGEST},
        "envelope": {"dof": 3, "joint_limits": [[-1.0, 1.0]] * 3, "max_torque_nm": 50.0, "max_contact_force_n": 20.0},
        "thresholds": {"min_success_rate": 0.5, "min_grasp_quality": 0.4, "max_safety_violations": 0},
        "stages": [
            {"id": "dataset", "type": "dataset_hash"},
            {"id": "replay", "type": "episode_replay", "needs": ["dataset"]},
            {"id": "safety", "type": "safety_envelope", "needs": ["replay"]},
            {"id": "grasp", "type": "grasp_quality", "needs": ["safety"]},
            {"id": "promote", "type": "policy_promotion", "needs": ["grasp"]},
        ],
    }
    spec.update(overrides)
    return spec

class RoboticsDagTests(unittest.TestCase):
    def setUp(self):
        (ROOT / ".tmp-test").mkdir(exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(dir=ROOT / ".tmp-test"))
        self.dataset = self.tmp / "inputs" / "dataset"
        self.dataset.mkdir(parents=True)
        self.episodes = [
            (0, [([0.0, 0.0, 0.0], [0.1, 0.0, 0.0]), ([0.1, 0.0, 0.0], [0.2, 0.0, 0.0])]),
            (1, [([0.0, 0.0, 0.0], [0.0, 0.1, 0.0]), ([0.0, 0.1, 0.0], [0.0, 0.2, 0.0])]),
        ]
        self._write_jsonl(self.episodes)
        self.metrics = {
            "policy_sha256": DIGEST,
            "traces": {str(ep): trace(frames) for ep, frames in self.episodes},
            "episodes": [
                {"episode": 0, "success": True, "grasp_quality": 0.72, "max_torque_nm": 30.0, "max_contact_force_n": 8.0},
                {"episode": 1, "success": True, "grasp_quality": 0.55, "max_torque_nm": 42.0, "max_contact_force_n": 12.0},
            ],
        }
        self._write_metrics()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write_jsonl(self, episodes, offset=0):
        lines = []
        for ep, frames in episodes:
            for frame, (state, action) in enumerate(frames):
                lines.append(json.dumps({"episode_index": ep, "frame_index": offset + frame, "observation.state": state, "action": action}))
        (self.dataset / "episodes.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _write_metrics(self, **overrides):
        metrics = dict(self.metrics)
        metrics.update(overrides)
        (self.tmp / "inputs" / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")

    def _write_dag(self, spec):
        path = self.tmp / "dag.json"
        path.write_text(json.dumps(spec), encoding="utf-8")
        return path
    def test_validate_dag_accepts_typed_dag_and_rejects_broken_graphs(self):
        self.assertEqual(validate_dag(dag()), [])
        cyclic = dag()
        cyclic["stages"][1]["needs"] = ["grasp"]
        self.assertTrue(any("cycle" in e for e in validate_dag(cyclic)), validate_dag(cyclic))
        unknown = dag()
        unknown["stages"][0]["type"] = "policy_magic"
        self.assertTrue(any("type must be one of" in e for e in validate_dag(unknown)))
        self.assertTrue(any("seeds" in e for e in validate_dag(dag(seeds=[]))))
        duplicated = dag()
        duplicated["stages"].append({"id": "dataset2", "type": "dataset_hash"})
        self.assertTrue(any("exactly one dataset_hash" in e for e in validate_dag(duplicated)))
    def test_dataset_hash_is_deterministic_and_detects_one_byte_mutation(self):
        first = run_dag(self._write_dag(dag()), self.tmp / "inputs", self.tmp / "run-a")
        second = run_dag(self._write_dag(dag()), self.tmp / "inputs", self.tmp / "run-b")
        self.assertEqual(first["dataset"]["dataset_sha256"], second["dataset"]["dataset_sha256"])
        self.assertEqual(first["dataset"]["content_sha256"], second["dataset"]["content_sha256"])
        self.assertEqual((first["dataset"]["episodes"], first["dataset"]["frames"]), (2, 4))
        raw = (self.dataset / "episodes.jsonl").read_text(encoding="utf-8")
        (self.dataset / "episodes.jsonl").write_text(raw.replace("0.2", "0.3", 1), encoding="utf-8")
        mutated = run_dag(self._write_dag(dag()), self.tmp / "inputs", self.tmp / "run-c")
        self.assertNotEqual(first["dataset"]["dataset_sha256"], mutated["dataset"]["dataset_sha256"])
        self.assertNotEqual(first["dataset"]["content_sha256"], mutated["dataset"]["content_sha256"])
    def test_parquet_dataset_hashes_and_replays(self):
        try:
            import pyarrow as pa
            import pyarrow.parquet as pq
        except ImportError:
            self.skipTest("pyarrow is not installed")
        parquet_dir = self.tmp / "inputs" / "dataset-parquet"
        (parquet_dir / "data" / "chunk-000").mkdir(parents=True)
        rows = {"episode_index": [], "frame_index": [], "observation.state": [], "action": []}
        for ep, frames in self.episodes:
            for frame, (state, action) in enumerate(frames):
                rows["episode_index"].append(ep)
                rows["frame_index"].append(ep * 2 + frame)
                rows["observation.state"].append(state)
                rows["action"].append(action)
        table = pa.table({
            "episode_index": pa.array(rows["episode_index"], type=pa.int64()),
            "frame_index": pa.array(rows["frame_index"], type=pa.int64()),
            "observation.state": pa.array(rows["observation.state"], type=pa.list_(pa.float32())),
            "action": pa.array(rows["action"], type=pa.list_(pa.float32())),
        })
        pq.write_table(table, parquet_dir / "data" / "chunk-000" / "file-000.parquet")
        loaded = load_episodes(parquet_dir)
        self.assertEqual([ep["episode"] for ep in loaded], [0, 1])
        self.assertEqual([f["frame"] for f in loaded[1]["frames"]], [2, 3])
        replay = replay_episodes(loaded, 3, {"0": trace(self.episodes[0][1]), "1": trace(self.episodes[1][1])})
        self.assertTrue(replay["trace_matches"], replay["mismatches"])
        spec = dag(dataset={"path": "dataset-parquet", "format": "parquet"})
        result = run_dag(self._write_dag(spec), self.tmp / "inputs", self.tmp / "run-parquet")
        self.assertEqual(result["promotion"]["verdict"], "promote")
    def test_replay_flags_a_stored_trace_mismatch(self):
        self._write_metrics(traces={"0": "0" * 64, "1": trace(self.episodes[1][1])})
        result = run_dag(self._write_dag(dag()), self.tmp / "inputs", self.tmp / "run-mismatch")
        self.assertEqual(result["promotion"]["verdict"], "block")
        self.assertIn("trace_mismatch", result["promotion"]["reasons"])
        replay = next(e for e in result["events"] if e["type"] == "episode_replay")
        self.assertIn("trace_mismatch:0", replay["metrics"]["mismatches"])
    def test_promotion_promotes_clean_run_and_verify_detects_tamper(self):
        out = self.tmp / "run-clean"
        result = run_dag(self._write_dag(dag()), self.tmp / "inputs", out)
        self.assertEqual(result["promotion"]["verdict"], "promote")
        self.assertEqual(result["promotion"]["reasons"], [])
        self.assertTrue(verify_result(out)["ok"])
        doc = json.loads((out / "result.json").read_text(encoding="utf-8"))
        doc["events"][2]["verdict"] = "fail"
        (out / "result.json").write_text(json.dumps(doc), encoding="utf-8")
        report = verify_result(out)
        self.assertFalse(report["ok"])
        self.assertTrue(any("hash mismatch" in e for e in report["errors"]))
    def test_promotion_blocked_on_safety_violation(self):
        bad = [(0, [([0.0, 0.0, 0.0], [1.5, 0.0, 0.0])]), (1, self.episodes[1][1])]
        self._write_jsonl(bad)
        self._write_metrics(traces={"0": trace(bad[0][1]), "1": trace(bad[1][1])})
        result = run_dag(self._write_dag(dag()), self.tmp / "inputs", self.tmp / "run-unsafe")
        self.assertEqual(result["promotion"]["verdict"], "block")
        self.assertIn("safety_violations_exceeded", result["promotion"]["reasons"])
        safety = next(e for e in result["events"] if e["type"] == "safety_envelope")
        self.assertTrue(safety["metrics"]["violations"][0].startswith("joint_limit:0:0"))
    def test_promotion_blocked_on_torque_and_grasp_quality(self):
        self._write_metrics(episodes=[
            {"episode": 0, "success": True, "grasp_quality": 0.2, "max_torque_nm": 30.0, "max_contact_force_n": 8.0},
            {"episode": 1, "success": False, "grasp_quality": 0.35, "max_torque_nm": 90.0, "max_contact_force_n": 12.0},
        ])
        thresholds = {"min_success_rate": 0.8, "min_grasp_quality": 0.4, "max_safety_violations": 0}
        result = run_dag(self._write_dag(dag(thresholds=thresholds)), self.tmp / "inputs", self.tmp / "run-quality")
        self.assertEqual(result["promotion"]["verdict"], "block")
        for reason in ("safety_violations_exceeded", "grasp_quality_below_threshold", "success_rate_below_threshold"):
            self.assertIn(reason, result["promotion"]["reasons"])
        safety = next(e for e in result["events"] if e["type"] == "safety_envelope")
        self.assertTrue(any(v.startswith("torque_exceeded:1") for v in safety["metrics"]["violations"]))
    def test_missing_metrics_entry_is_a_named_refusal(self):
        self._write_metrics(episodes=[self.metrics["episodes"][0]])
        with self.assertRaises(RoboticsDagError) as caught:
            run_dag(self._write_dag(dag()), self.tmp / "inputs", self.tmp / "run-missing")
        self.assertEqual(caught.exception.reason, "metrics_incomplete")
    def test_cli_robotics_run_and_verify_exit_codes(self):
        dag_path = self._write_dag(dag())
        out = self.tmp / "run-cli"
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = main(["robotics", "run", "--dag", str(dag_path), "--inputs", str(self.tmp / "inputs"), "--out", str(out)])
        self.assertEqual(code, 0, stdout.getvalue())
        self.assertEqual(json.loads(stdout.getvalue())["promotion"]["verdict"], "promote")
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(main(["robotics", "verify", str(out)]), 0)
        self.assertTrue(json.loads(stdout.getvalue())["ok"])
        self._write_metrics(policy_sha256="c" * 64)
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = main(["robotics", "run", "--dag", str(dag_path), "--inputs", str(self.tmp / "inputs"), "--out", str(self.tmp / "run-blocked")])
        self.assertEqual(code, 1)
        self.assertIn("policy_sha256_mismatch", json.loads(stdout.getvalue())["promotion"]["reasons"])
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            bad = self._write_dag(dag(seeds=[]))
            code = main(["robotics", "run", "--dag", str(bad), "--inputs", str(self.tmp / "inputs"), "--out", str(self.tmp / "run-bad")])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(stdout.getvalue())["error"], "dag_invalid")
    def test_promotion_must_depend_on_every_stage(self):
        detached = dag()
        detached["stages"][-1]["needs"] = []
        errors = validate_dag(detached)
        self.assertTrue(any("policy_promotion must depend on every other stage" in e for e in errors), errors)
        partial = dag()
        partial["stages"][3]["needs"] = []
        errors = validate_dag(partial)
        self.assertTrue(any("missing dependency on dataset, replay, safety" in e for e in errors), errors)
        with self.assertRaises(RoboticsDagError) as caught:
            run_dag(self._write_dag(detached), self.tmp / "inputs", self.tmp / "run-bypass")
        self.assertEqual(caught.exception.reason, "dag_invalid")
    def test_empty_dataset_file_is_a_named_refusal(self):
        (self.dataset / "episodes.jsonl").write_text("\n\n", encoding="utf-8")
        with self.assertRaises(RoboticsDagError) as caught:
            load_episodes(self.dataset)
        self.assertEqual(caught.exception.reason, "dataset_empty")
        with self.assertRaises(RoboticsDagError) as caught:
            run_dag(self._write_dag(dag()), self.tmp / "inputs", self.tmp / "run-empty")
        self.assertEqual(caught.exception.reason, "dataset_empty")
    def test_corrupt_parquet_is_a_named_refusal(self):
        try:
            import pyarrow  # noqa: F401
        except ImportError:
            self.skipTest("pyarrow is not installed")
        parquet_dir = self.tmp / "inputs" / "dataset-corrupt"
        parquet_dir.mkdir(parents=True)
        (parquet_dir / "data.parquet").write_bytes(b"not a parquet file")
        with self.assertRaises(RoboticsDagError) as caught:
            load_episodes(parquet_dir)
        self.assertEqual(caught.exception.reason, "dataset_invalid_parquet")

if __name__ == "__main__":
    unittest.main()
