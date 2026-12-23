import json
import math
import random
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dirgha_science import compare as cmp
from dirgha_science import signing
from dirgha_science.envelope import RunEnvelope, verify_run
from dirgha_science.task import load_task

FIXTURES = ROOT / "tests" / "fixtures" / "convergence"
TASK = FIXTURES / "sweep-task"


def _write_run(runs_root: Path, run_id: str, payload: dict, *, ed_key=None) -> Path:
    """A verifiable run envelope with one sealed evaluation, no evaluator call."""
    task = load_task(TASK)
    run_dir = Path(runs_root) / task.spec.task_id / run_id
    env = RunEnvelope(run_dir, task, agent="none/baseline", model="none")
    env.record("sealed_evaluation", payload)
    env.write_receipt(ed25519_key=ed_key)
    return run_dir


def _draw(seed: int, mean: float, size: int, sd: float = 0.05) -> list[float]:
    rng = random.Random(seed)
    return [rng.gauss(mean, sd) for _ in range(size)]


class CompareTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        private_pem, public_pem = signing.generate_keypair()
        cls.key = signing.load_private(private_pem)
        cls.public = signing.load_public(public_pem)
        _, other_public_pem = signing.generate_keypair()
        cls.other_public = signing.load_public(other_public_pem)

    def setUp(self):
        (ROOT / ".tmp-test").mkdir(exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(dir=ROOT / ".tmp-test"))
        self.runs = self.tmp / "runs"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_with(self, run_id: str, payload: dict, *, signed: bool = True) -> Path:
        return _write_run(self.runs, run_id, payload, ed_key=self.key if signed else None)

    def compare(self, run_ids, metric="item_scores", **kwargs):
        kwargs.setdefault("public_key", self.public)
        kwargs.setdefault("resamples", 500)
        return cmp.compare(run_ids, metric, runs_root=self.runs, **kwargs)

    def test_the_documented_defaults_are_the_ones_a_caller_gets(self):
        self.assertEqual(cmp.DEFAULT_METHOD, "studentized")
        self.assertEqual(cmp.DEFAULT_LEVEL, 0.95)
        self.assertEqual(cmp.DEFAULT_RESAMPLES, 10_000)
        self.assertEqual(cmp.DEFAULT_SEED, 0)


class KnownDifferenceTests(CompareTestCase):
    def test_two_runs_with_a_known_difference_give_an_interval_that_excludes_zero(self):
        baseline = _draw(11, 1.00, 60)
        candidate = _draw(12, 1.10, 60)
        self.run_with("20260101T000000-aaaaaa", {"score": 1.0, "item_scores": baseline})
        self.run_with("20260101T000001-bbbbbb", {"score": 1.0, "item_scores": candidate})

        record = self.compare(["20260101T000000-aaaaaa", "20260101T000001-bbbbbb"], resamples=1000)

        statistic = record["statistic"]
        self.assertEqual(record["schema"], cmp.COMPARISON_SCHEMA)
        self.assertEqual(record["design"], "unpaired")
        self.assertEqual(statistic["sample_size"], {"baseline": 60, "candidate": 60})
        expected = math.fsum(candidate) / 60 - math.fsum(baseline) / 60
        self.assertAlmostEqual(statistic["value"], expected, places=12)
        self.assertGreater(statistic["value"], 0.05)
        self.assertLess(record["interval"]["low"], statistic["value"])
        self.assertGreater(record["interval"]["high"], statistic["value"])
        self.assertGreater(record["interval"]["low"], 0.0)
        self.assertFalse(record["interval"]["contains_zero"])
        self.assertTrue(record["convergence"]["all_converged"])

    def test_a_noise_sized_difference_keeps_zero_inside_the_interval(self):
        self.run_with("20260101T000002-cccccc", {"item_scores": _draw(21, 1.0, 40)})
        self.run_with("20260101T000003-dddddd", {"item_scores": _draw(22, 1.0, 40)})

        record = self.compare(["20260101T000002-cccccc", "20260101T000003-dddddd"], resamples=1000)

        self.assertTrue(record["interval"]["contains_zero"])
        self.assertLess(record["interval"]["low"], 0.0)
        self.assertGreater(record["interval"]["high"], 0.0)

    def test_replicate_runs_per_arm_are_one_observation_each(self):
        ids = {"baseline": [], "candidate": []}
        for index in range(3):
            baseline_id = f"20260101T00010{index}-base{index:02d}"
            candidate_id = f"20260101T00020{index}-cand{index:02d}"
            self.run_with(baseline_id, {"score": 0.80 + index * 0.01})
            self.run_with(candidate_id, {"score": 0.90 + index * 0.01})
            ids["baseline"].append(baseline_id)
            ids["candidate"].append(candidate_id)

        record = self.compare(ids, metric="score", resamples=1000)

        self.assertEqual(record["statistic"]["sample_size"], {"baseline": 3, "candidate": 3})
        self.assertAlmostEqual(record["statistic"]["value"], 0.10, places=12)
        self.assertGreater(record["interval"]["low"], 0.0)

    def test_paired_design_uses_pairwise_differences(self):
        baseline = _draw(31, 1.0, 30)
        candidate = [value + 0.2 for value in baseline]
        self.run_with("20260101T000004-eeeeee", {"item_scores": baseline})
        self.run_with("20260101T000005-ffffff", {"item_scores": candidate})

        record = self.compare(
            ["20260101T000004-eeeeee", "20260101T000005-ffffff"],
            paired=True,
            resamples=1000,
        )

        self.assertEqual(record["design"], "paired")
        self.assertAlmostEqual(record["statistic"]["value"], 0.2, places=12)
        self.assertAlmostEqual(record["interval"]["low"], 0.2, places=12)
        self.assertAlmostEqual(record["interval"]["high"], 0.2, places=12)


class DeterminismTests(CompareTestCase):
    def setUp(self):
        super().setUp()
        self.run_with("20260101T000010-aaaaaa", {"item_scores": _draw(41, 1.0, 25)})
        self.run_with("20260101T000011-bbbbbb", {"item_scores": _draw(42, 1.05, 25)})
        self.ids = ["20260101T000010-aaaaaa", "20260101T000011-bbbbbb"]

    def test_the_same_seed_gives_the_same_interval(self):
        first = self.compare(self.ids, seed=7)
        second = self.compare(self.ids, seed=7)
        self.assertEqual(first["interval"], second["interval"])
        self.assertEqual(first["statistic"]["value"], second["statistic"]["value"])

    def test_a_different_seed_moves_the_interval_but_not_the_delta(self):
        first = self.compare(self.ids, seed=7)
        second = self.compare(self.ids, seed=8)
        self.assertEqual(first["statistic"]["value"], second["statistic"]["value"])
        self.assertTrue(
            first["interval"]["low"] != second["interval"]["low"]
            or first["interval"]["high"] != second["interval"]["high"]
        )

    def test_the_record_states_the_bootstrap_parameters(self):
        record = self.compare(self.ids, level=0.9, resamples=500, seed=99)
        interval = record["interval"]
        self.assertEqual(interval["method"], "studentized")
        self.assertEqual(interval["level"], 0.9)
        self.assertEqual(interval["resamples"], 500)
        self.assertEqual(interval["seed"], 99)

    def test_both_bootstrap_methods_are_offered_and_recorded(self):
        studentized = self.compare(self.ids, method="studentized")
        percentile = self.compare(self.ids, method="percentile")
        self.assertEqual(studentized["interval"]["method"], "studentized")
        self.assertEqual(percentile["interval"]["method"], "percentile")
        self.assertEqual(studentized["statistic"]["value"], percentile["statistic"]["value"])
        self.assertNotEqual(
            (studentized["interval"]["low"], studentized["interval"]["high"]),
            (percentile["interval"]["low"], percentile["interval"]["high"]),
        )

    def test_an_unknown_bootstrap_method_is_refused(self):
        with self.assertRaises(cmp.ComparisonRefused) as caught:
            self.compare(self.ids, method="jackknife")
        self.assertEqual(caught.exception.reason, cmp.REFUSAL_INVALID_BOOTSTRAP)


class RefusalTests(CompareTestCase):
    def test_a_missing_run_is_refused(self):
        self.run_with("20260101T000020-aaaaaa", {"item_scores": _draw(51, 1.0, 10)})
        with self.assertRaises(cmp.ComparisonRefused) as caught:
            self.compare(["20260101T000020-aaaaaa", "20260101T000021-nothere"])
        self.assertEqual(caught.exception.reason, cmp.REFUSAL_RUN_MISSING)
        self.assertIn("nothere", str(caught.exception))

    def test_a_tampered_receipt_is_refused_with_a_named_reason(self):
        self.run_with("20260101T000022-aaaaaa", {"item_scores": _draw(52, 1.0, 10)})
        tampered = self.run_with("20260101T000023-bbbbbb", {"item_scores": _draw(53, 1.1, 10)})
        events_path = tampered / "events.jsonl"
        records = [json.loads(line) for line in events_path.read_text(encoding="utf-8").splitlines()]
        records[-1]["payload"]["item_scores"][0] += 5.0
        events_path.write_text(
            "".join(json.dumps(record, sort_keys=True) + "\n" for record in records),
            encoding="utf-8",
        )
        self.assertFalse(verify_run(tampered, public_key=self.public).ok)

        with self.assertRaises(cmp.ComparisonRefused) as caught:
            self.compare(["20260101T000022-aaaaaa", "20260101T000023-bbbbbb"])
        self.assertEqual(caught.exception.reason, cmp.REFUSAL_RECEIPT_UNVERIFIED)
        self.assertIn("hash mismatch", str(caught.exception))

    def test_a_run_without_the_metric_is_refused(self):
        self.run_with("20260101T000024-aaaaaa", {"score": 0.9})
        self.run_with("20260101T000025-bbbbbb", {"score": 0.95})
        with self.assertRaises(cmp.ComparisonRefused) as caught:
            self.compare(
                ["20260101T000024-aaaaaa", "20260101T000025-bbbbbb"],
                metric="accuracy",
            )
        self.assertEqual(caught.exception.reason, cmp.REFUSAL_METRIC_MISSING)
        self.assertIn("accuracy", str(caught.exception))

    def test_a_non_numeric_metric_is_refused(self):
        self.run_with("20260101T000026-aaaaaa", {"item_scores": ["0.9", "0.8"]})
        self.run_with("20260101T000027-bbbbbb", {"item_scores": [0.9, 0.8]})
        with self.assertRaises(cmp.ComparisonRefused) as caught:
            self.compare(["20260101T000026-aaaaaa", "20260101T000027-bbbbbb"])
        self.assertEqual(caught.exception.reason, cmp.REFUSAL_METRIC_NOT_NUMERIC)

    def test_one_observation_per_arm_is_not_an_interval(self):
        self.run_with("20260101T000028-aaaaaa", {"score": 0.90})
        self.run_with("20260101T000029-bbbbbb", {"score": 0.94})
        with self.assertRaises(cmp.ComparisonRefused) as caught:
            self.compare(["20260101T000028-aaaaaa", "20260101T000029-bbbbbb"], metric="score")
        self.assertEqual(caught.exception.reason, cmp.REFUSAL_INSUFFICIENT_SAMPLES)
        self.assertIn("at least 2", str(caught.exception))

    def test_an_unconverged_sweep_is_refused_not_compared(self):
        block = {"converged": False, "criterion": "max|delta| <= 1e-6", "iterations": 4000,
                 "residual": 0.42}
        self.run_with("20260101T000030-aaaaaa", {"item_scores": _draw(61, 1.0, 10)})
        self.run_with(
            "20260101T000031-bbbbbb",
            {"item_scores": _draw(62, 1.1, 10), "convergence": block},
        )
        with self.assertRaises(cmp.ComparisonRefused) as caught:
            self.compare(["20260101T000030-aaaaaa", "20260101T000031-bbbbbb"])
        self.assertEqual(caught.exception.reason, "unconverged-sweep")
        self.assertIn("4000", str(caught.exception))

    def test_a_malformed_convergence_block_is_refused_under_its_own_name(self):
        self.run_with("20260101T000032-aaaaaa", {"item_scores": _draw(63, 1.0, 10)})
        self.run_with(
            "20260101T000033-bbbbbb",
            {"item_scores": _draw(64, 1.1, 10), "convergence": {"converged": False}},
        )
        with self.assertRaises(cmp.ComparisonRefused) as caught:
            self.compare(["20260101T000032-aaaaaa", "20260101T000033-bbbbbb"])
        self.assertEqual(caught.exception.reason, "convergence-block-invalid")

    def test_an_unsigned_run_needs_an_explicit_opt_in(self):
        self.run_with("20260101T000034-aaaaaa", {"item_scores": _draw(65, 1.0, 10)}, signed=False)
        self.run_with("20260101T000035-bbbbbb", {"item_scores": _draw(66, 1.1, 10)})
        ids = ["20260101T000034-aaaaaa", "20260101T000035-bbbbbb"]
        with self.assertRaises(cmp.ComparisonRefused) as caught:
            cmp.compare(ids, "item_scores", runs_root=self.runs)
        self.assertEqual(caught.exception.reason, cmp.REFUSAL_RECEIPT_UNSIGNED)

        record = cmp.compare(ids, "item_scores", runs_root=self.runs, allow_unsigned=True)
        self.assertEqual(record["runs"]["baseline"][0]["trust"], "chain-only")

    def test_arms_must_be_named_when_the_list_is_longer_than_two(self):
        for index in range(3):
            self.run_with(f"20260101T00003{index}-run{index:04d}", {"item_scores": [0.1, 0.2]})
        ids = [f"20260101T00003{index}-run{index:04d}" for index in range(3)]
        with self.assertRaises(cmp.ComparisonRefused) as caught:
            self.compare(ids)
        self.assertEqual(caught.exception.reason, cmp.REFUSAL_AMBIGUOUS_ARMS)

    def test_the_same_run_cannot_sit_in_both_arms(self):
        run_id = "20260101T000040-aaaaaa"
        self.run_with(run_id, {"item_scores": _draw(67, 1.0, 10)})
        with self.assertRaises(cmp.ComparisonRefused) as caught:
            self.compare({"baseline": [run_id], "candidate": [run_id]})
        self.assertEqual(caught.exception.reason, cmp.REFUSAL_DUPLICATE_RUN)

    def test_an_out_of_range_resample_count_is_refused(self):
        self.run_with("20260101T000041-aaaaaa", {"item_scores": _draw(68, 1.0, 10)})
        self.run_with("20260101T000042-bbbbbb", {"item_scores": _draw(69, 1.1, 10)})
        with self.assertRaises(cmp.ComparisonRefused) as caught:
            self.compare(["20260101T000041-aaaaaa", "20260101T000042-bbbbbb"], resamples=10)
        self.assertEqual(caught.exception.reason, cmp.REFUSAL_INVALID_BOOTSTRAP)

    def test_directories_that_are_not_runs_are_refused(self):
        (self.runs / "empty-task" / "20260101T000043-cccccc").mkdir(parents=True)
        self.run_with("20260101T000044-dddddd", {"item_scores": _draw(70, 1.0, 10)})
        with self.assertRaises(cmp.ComparisonRefused) as caught:
            self.compare(["20260101T000043-cccccc", "20260101T000044-dddddd"])
        self.assertEqual(caught.exception.reason, cmp.REFUSAL_NOT_A_RUN)


class SignedRecordTests(CompareTestCase):
    def setUp(self):
        super().setUp()
        self.baseline = self.run_with(
            "20260101T000050-aaaaaa", {"item_scores": _draw(71, 1.0, 20)}
        )
        self.candidate = self.run_with(
            "20260101T000051-bbbbbb", {"item_scores": _draw(72, 1.08, 20)}
        )
        self.ids = ["20260101T000050-aaaaaa", "20260101T000051-bbbbbb"]
        self.out = self.tmp / "comparisons"

    def test_the_record_is_signed_and_binds_its_inputs(self):
        record = self.compare(self.ids, private_key=self.key, out_dir=self.out)
        path = self.out / cmp.RECORD_NAME
        self.assertTrue(path.is_file())

        receipt = json.loads(path.read_text(encoding="utf-8"))
        payload = receipt["payload"]
        self.assertEqual(receipt["algorithm"], "Ed25519")
        self.assertEqual(payload["metric"], "item_scores")
        self.assertEqual(payload["interval"]["seed"], 0)
        self.assertEqual(payload["interval"]["resamples"], 500)
        self.assertEqual(payload["interval"]["level"], 0.95)
        self.assertEqual(payload["interval"]["method"], "studentized")
        self.assertEqual(payload["design"], "unpaired")

        for arm in ("baseline", "candidate"):
            entry = payload["runs"][arm][0]
            run_receipt = json.loads(
                (self.runs / entry["task_id"] / entry["run_id"] / "receipt.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(entry["manifest_sha256"], run_receipt["manifest_sha256"])
            self.assertEqual(entry["receipt_head"], run_receipt["head_hash"])
            self.assertRegex(entry["receipt_sha256"], r"^[a-f0-9]{64}$")

        self.assertAlmostEqual(payload["statistic"]["value"], record["statistic"]["value"])

    def test_a_signed_record_verifies_and_rederives_its_interval(self):
        record = self.compare(self.ids, private_key=self.key, out_dir=self.out)
        report = cmp.verify_comparison(self.out / cmp.RECORD_NAME, public_key=self.public)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["reason"], "ok")
        self.assertAlmostEqual(report["recomputed"]["delta"], record["statistic"]["value"], places=12)
        self.assertAlmostEqual(report["recomputed"]["low"], record["interval"]["low"], places=12)
        self.assertAlmostEqual(report["recomputed"]["high"], record["interval"]["high"], places=12)

    def test_the_wrong_public_key_does_not_verify(self):
        self.compare(self.ids, private_key=self.key, out_dir=self.out)
        report = cmp.verify_comparison(self.out / cmp.RECORD_NAME, public_key=self.other_public)
        self.assertFalse(report["ok"])

    def test_an_edited_interval_is_caught_after_signing(self):
        self.compare(self.ids, private_key=self.key, out_dir=self.out)
        path = self.out / cmp.RECORD_NAME
        receipt = json.loads(path.read_text(encoding="utf-8"))
        receipt["payload"]["interval"]["low"] = -1.0
        path.write_text(json.dumps(receipt), encoding="utf-8")
        self.assertFalse(cmp.verify_comparison(path, public_key=self.public)["ok"])

    def test_signing_without_a_destination_is_a_programming_error(self):
        with self.assertRaises(ValueError):
            self.compare(self.ids, private_key=self.key)


class CoverageTests(unittest.TestCase):
    """The SCI-06 gate: the interval holds the true difference ~95 times in 100.

    One hundred synthetic comparisons, each two independent twelve-observation
    draws from normal distributions 0.10 apart (sd 0.25): the recorded interval
    must contain the true 0.10 about 95 times. Below ~92 means the method
    overclaims, which is the one thing a comparison record must never do.
    """

    def test_coverage_of_simulated_draws_matches_the_nominal_level(self):
        truth = 0.10
        covered = 0
        draws = 100
        for draw in range(draws):
            baseline = _draw(1000 + draw, 1.0, 12, sd=0.25)
            candidate = _draw(2000 + draw, 1.0 + truth, 12, sd=0.25)
            interval = cmp.bootstrap_interval(
                baseline, candidate, level=0.95, resamples=250, seed=draw
            )
            if interval["low"] <= truth <= interval["high"]:
                covered += 1
        print(f"\nCOVERAGE: {covered}/100 draws held the true difference")
        self.assertGreaterEqual(covered, 92, f"coverage {covered}/100 is under the gate")
        self.assertLessEqual(covered, 98, f"coverage {covered}/100 is above the gate")
        self.assertEqual(draws, 100)


if __name__ == "__main__":
    unittest.main()
