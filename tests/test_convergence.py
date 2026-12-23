import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dirgha_science import convergence
from dirgha_science.cli import main as cli_main
from dirgha_science.envelope import verify_run
from dirgha_science.task import (
    canonical_json,
    check_conformance,
    load_task,
    run_evaluator,
    sha256_bytes,
)

FIXTURES = ROOT / "tests" / "fixtures" / "convergence"
SCHEMA_FILE = ROOT / "dirgha_science" / "schema" / "convergence.schema.json"

CONVERGED = {"converged": True, "criterion": "max|delta| <= 1e-6 over 3 consecutive iterations",
             "iterations": 34, "residual": 2.4e-07}
UNCONVERGED = {"converged": False, "criterion": "max|delta| <= 1e-6 over 3 consecutive iterations",
               "iterations": 4000, "residual": 0.42}


def _events(run_dir):
    lines = (Path(run_dir) / "events.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def _event(records, event_type):
    return next(rec for rec in records if rec["type"] == event_type)


def _write_legacy_run(root: Path) -> Path:
    """A pre-block v1 envelope, written by hand the way P0 wrote them."""
    run_dir = root / "legacy-task" / "20260101T000000-abcdef"
    (run_dir / "attempts").mkdir(parents=True)
    (run_dir / "evidence").mkdir()
    (run_dir / "paper").mkdir()
    manifest = {
        "task_id": "legacy-task", "task_version": "0.1.0",
        "task_sha256": "0" * 64, "evaluator_sha256": "1" * 64, "spec_sha256": "2" * 64,
        "agent": "none/baseline", "model": "none",
        "dirgha_science_version": "0.1.0", "created_at": "2026-01-01T00:00:00+00:00",
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                                           encoding="utf-8")
    genesis = sha256_bytes(canonical_json(manifest))
    event = {"seq": 0, "ts": "2026-01-01T00:00:01+00:00", "type": "sealed_evaluation",
             "payload": {"program": "program_0", "score": 0.91, "exit_code": 0, "sealed": True},
             "prev_hash": genesis}
    event["hash"] = sha256_bytes(canonical_json(event))
    (run_dir / "events.jsonl").write_text(json.dumps(event, sort_keys=True) + "\n", encoding="utf-8")
    receipt = {"task_id": "legacy-task", "manifest_sha256": genesis, "head_hash": event["hash"],
               "last_seq": 0, "scheme": "unsigned-dev", "signature": None,
               "issued_at": "2026-01-01T00:00:02+00:00"}
    (run_dir / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n",
                                          encoding="utf-8")
    return run_dir


class ConvergenceBlockTests(unittest.TestCase):
    def test_complete_block_is_valid(self):
        self.assertEqual(convergence.validate_convergence_block(CONVERGED), [])

    def test_extra_members_are_allowed(self):
        block = dict(CONVERGED, metric="energy", tolerance=1e-06)
        self.assertEqual(convergence.validate_convergence_block(block), [])

    def test_each_required_member_is_enforced(self):
        for field in convergence.REQUIRED_FIELDS:
            with self.subTest(field=field):
                block = dict(CONVERGED)
                del block[field]
                errors = convergence.validate_convergence_block(block)
                self.assertTrue(any(field in err for err in errors), errors)

    def test_bad_values_are_rejected(self):
        cases = {
            "converged": "false",
            "criterion": "  ",
            "iterations": 3.5,
            "residual": "0.42",
        }
        for field, value in cases.items():
            with self.subTest(field=field):
                block = dict(CONVERGED, **{field: value})
                self.assertTrue(convergence.validate_convergence_block(block))

    def test_boolean_residual_and_negative_iterations_are_rejected(self):
        self.assertTrue(convergence.validate_convergence_block(dict(CONVERGED, residual=True)))
        self.assertTrue(convergence.validate_convergence_block(dict(CONVERGED, iterations=-1)))

    def test_non_finite_residual_is_rejected(self):
        self.assertTrue(convergence.validate_convergence_block(dict(CONVERGED, residual=float("nan"))))

    def test_json_schema_mirrors_python_required_fields(self):
        schema = json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))
        self.assertEqual(tuple(schema["required"]), convergence.REQUIRED_FIELDS)
        self.assertEqual(schema["$id"], "https://dirgha.ai/schema/convergence.schema.json")
        self.assertEqual(set(schema["properties"]), set(convergence.REQUIRED_FIELDS))
        self.assertTrue(schema["properties"]["converged"])

    def test_refusal_reason_names_unconverged_sweep(self):
        self.assertEqual(convergence.refusal_reason(CONVERGED), None)
        self.assertEqual(convergence.refusal_reason(None), None)
        self.assertEqual(convergence.refusal_reason(UNCONVERGED),
                         convergence.REFUSAL_UNCONVERGED_SWEEP)
        self.assertEqual(convergence.REFUSAL_UNCONVERGED_SWEEP, "unconverged-sweep")

    def test_malformed_block_refuses_with_its_own_reason(self):
        self.assertEqual(convergence.refusal_reason({"converged": False}),
                         convergence.REFUSAL_CONVERGENCE_BLOCK_INVALID)


class ConvergenceEvaluationTests(unittest.TestCase):
    def test_converged_sweep_scores_and_keeps_its_block(self):
        task = load_task(FIXTURES / "sweep-task")
        result = run_evaluator(task, task.root / "program_0")
        self.assertFalse(result.refused)
        self.assertIsNone(result.refusal_reason)
        self.assertAlmostEqual(result.score, 0.91)
        self.assertEqual(result.convergence["converged"], True)
        self.assertEqual(result.convergence["iterations"], 34)

    def test_low_score_is_not_a_refusal(self):
        task = load_task(FIXTURES / "sweep-task")
        result = run_evaluator(task, task.root / "broken_program")
        self.assertFalse(result.refused)
        self.assertAlmostEqual(result.score, 0.02)

    def test_unconverged_sweep_is_refused_with_named_reason(self):
        task = load_task(FIXTURES / "unconverged-baseline")
        result = run_evaluator(task, task.root / "program_0")
        self.assertTrue(result.refused)
        self.assertIsNone(result.score)
        self.assertEqual(result.refusal_reason, "unconverged-sweep")

    def test_unconverged_baseline_fails_conformance(self):
        report = check_conformance(load_task(FIXTURES / "unconverged-baseline"))
        self.assertFalse(report.passed)
        self.assertIn("unconverged-sweep", " ".join(report.errors))
        self.assertEqual(report.baseline_refusal, "unconverged-sweep")
        self.assertIsNone(report.baseline_score)
        self.assertEqual(report.to_dict()["baseline_refusal"], "unconverged-sweep")

    def test_converged_baseline_passes_conformance_without_refusal_keys(self):
        report = check_conformance(load_task(FIXTURES / "sweep-task"))
        self.assertTrue(report.passed)
        self.assertNotIn("baseline_refusal", report.to_dict())
        self.assertNotIn("broken_refusal", report.to_dict())

    def test_broken_control_that_never_converged_fails_the_gate_by_refusal(self):
        report = check_conformance(load_task(FIXTURES / "unconverged-control"))
        self.assertTrue(report.passed)
        self.assertIsNone(report.broken_score)
        self.assertEqual(report.broken_refusal, "unconverged-sweep")
        self.assertAlmostEqual(report.baseline_score, 0.91)


class ConvergenceRunTests(unittest.TestCase):
    def setUp(self):
        (ROOT / ".tmp-test").mkdir(exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(dir=ROOT / ".tmp-test"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, fixture, copy=False):
        task_dir = FIXTURES / fixture
        if copy:
            task_dir = self.tmp / fixture
            shutil.copytree(FIXTURES / fixture, task_dir)
        code = cli_main(["run", str(task_dir), "--out", str(self.tmp / "runs")])
        run_dirs = sorted((self.tmp / "runs").glob("*/*"))
        return code, run_dirs

    def test_run_records_convergence_block_and_schema_version(self):
        code, run_dirs = self._run("sweep-task")
        self.assertEqual(code, 0)
        run_dir = run_dirs[-1]
        manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["run_schema"], convergence.RUN_SCHEMA)
        payload = _event(_events(run_dir), "sealed_evaluation")["payload"]
        self.assertAlmostEqual(payload["score"], 0.91)
        self.assertEqual(payload["convergence"], CONVERGED)
        self.assertEqual(verify_run(run_dir).ok, True)

    def test_run_refuses_sweep_that_converged_only_during_conformance(self):
        code, run_dirs = self._run("flaky-sweep", copy=True)
        self.assertEqual(code, 3)
        run_dir = run_dirs[-1]
        records = _events(run_dir)
        refused = _event(records, "evaluator_refused")["payload"]
        self.assertEqual(refused["reason"], "unconverged-sweep")
        self.assertIsNone(refused["score"])
        self.assertFalse(refused["convergence"]["converged"])
        self.assertEqual(refused["convergence"]["iterations"], 4000)
        self.assertAlmostEqual(refused["convergence"]["residual"], 0.31)
        self.assertFalse([rec for rec in records if rec["type"] == "sealed_evaluation"])
        self.assertEqual(verify_run(run_dir).ok, True)

    def test_run_stops_at_conformance_when_the_baseline_never_converged(self):
        code, run_dirs = self._run("unconverged-baseline")
        self.assertEqual(code, 1)
        self.assertEqual(run_dirs, [])

    def test_convergence_block_is_covered_by_the_chain(self):
        code, run_dirs = self._run("sweep-task")
        self.assertEqual(code, 0)
        run_dir = run_dirs[-1]
        events_path = run_dir / "events.jsonl"
        records = _events(run_dir)
        for rec in records:
            if rec["type"] == "sealed_evaluation":
                rec["payload"]["convergence"]["converged"] = False
        events_path.write_text("".join(json.dumps(rec, sort_keys=True) + "\n" for rec in records),
                              encoding="utf-8")
        self.assertFalse(verify_run(run_dir).ok)

    def test_legacy_run_without_block_still_verifies(self):
        run_dir = _write_legacy_run(self.tmp)
        report = verify_run(run_dir)
        self.assertTrue(report.ok, report.to_dict()["errors"])
        self.assertNotIn("run_schema", json.loads((run_dir / "manifest.json").read_text(encoding="utf-8")))
        self.assertNotIn("convergence", _events(run_dir)[0]["payload"])


if __name__ == "__main__":
    unittest.main()
