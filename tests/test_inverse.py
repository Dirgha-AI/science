"""SCI-09: a differentiable forward model and a gradient inverse problem as a run.

The model is a two-term decaying exponential, its gradients come from the
reverse-mode autodiff in ``dirgha_science.inverse``, and the fit is recorded
through the same envelope and convergence block as any other run: a converged
fit scores, an unconverged fit is refused with ``unconverged-sweep``.
"""
import json
import math
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dirgha_science import convergence, inverse
from dirgha_science.cli import main as cli_main
from dirgha_science.envelope import verify_run

FIXTURES = ROOT / "tests" / "fixtures" / "inverse"
TRUTH = sorted([(2.0, 1.2), (0.8, 6.0)], key=lambda mode: mode[1])


def _events(run_dir):
    lines = (Path(run_dir) / "events.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def _event(records, event_type):
    return next((rec for rec in records if rec["type"] == event_type), None)


def _loss(times, values, amps, taus):
    predicted = [sum(a * math.exp(-t / tau) for a, tau in zip(amps, taus)) for t in times]
    return sum((p - v) ** 2 for p, v in zip(predicted, values)) / len(values)


class AutodiffTests(unittest.TestCase):
    def setUp(self):
        self.model = inverse.MultiExponential(terms=2)
        self.times = [0.0, 0.5, 1.0, 2.0, 4.0]
        self.values = [2.8, 2.05, 1.55, 1.0, 0.55]

    def _loss(self, z):
        nodes = [inverse.Var(value) for value in z]
        return inverse.mse_loss(self.model.predict(nodes, self.times), self.values)

    def test_model_gradients_match_finite_differences(self):
        z = [1.3, 0.7, 0.2, 1.5]
        nodes = [inverse.Var(value) for value in z]
        analytic = inverse.gradient(
            inverse.mse_loss(self.model.predict(nodes, self.times), self.values), nodes)
        for index in range(len(z)):
            up, down = list(z), list(z)
            up[index] += 1e-6
            down[index] -= 1e-6
            numeric = (self._loss(up).value - self._loss(down).value) / 2e-6
            with self.subTest(parameter=index):
                self.assertAlmostEqual(analytic[index], numeric, places=6)

    def test_decay_constants_stay_positive_under_the_optimiser(self):
        # tau = exp(phi), so even a large negative searched value is a valid decay.
        natural = self.model.natural([1.0, 1.0, -30.0, 2.0])
        self.assertGreater(natural["tau"][0], 0.0)
        self.assertLess(natural["tau"][0], 1e-12)
        with self.assertRaises(inverse.InverseProblemError):
            self.model.pack([1.0, 1.0], [1.0, 0.0])

    def test_unknown_optimiser_is_rejected(self):
        with self.assertRaises(inverse.InverseProblemError):
            inverse.OptimiserConfig(name="spsa").validate()
        with self.assertRaises(inverse.InverseProblemError):
            inverse.OptimiserConfig.from_dict({"momentum": 0.9})


class FitTests(unittest.TestCase):
    def setUp(self):
        self.problem = inverse.load_problem(FIXTURES / "recovery-task")

    def test_synthetic_forward_model_is_recovered_within_one_percent(self):
        fitted = self.problem.solve()
        self.assertTrue(fitted.converged, fitted.convergence)
        recovered = sorted(zip(fitted.parameters["a"], fitted.parameters["tau"]),
                           key=lambda mode: mode[1])
        for (got_a, got_tau), (want_a, want_tau) in zip(recovered, TRUTH):
            with self.subTest(tau=want_tau):
                self.assertLess(abs(got_a - want_a) / abs(want_a), 0.01)
                self.assertLess(abs(got_tau - want_tau) / abs(want_tau), 0.01)
        self.assertLess(fitted.residual, 1e-5)

    def test_convergence_block_is_valid_and_not_refused(self):
        fitted = self.problem.solve()
        block = fitted.convergence
        self.assertEqual(convergence.validate_convergence_block(block), [])
        self.assertIsNone(convergence.refusal_reason(block))
        self.assertEqual(block["criterion"], "max|dL/dz| <= 1e-09")
        self.assertEqual(block["residual"], fitted.residual)
        self.assertAlmostEqual(math.sqrt(fitted.loss), fitted.residual)

    def test_loss_trace_starts_high_and_ends_low(self):
        fitted = self.problem.solve()
        self.assertGreater(len(fitted.loss_trace), 2)
        self.assertLess(fitted.loss_trace[-1]["loss"], fitted.loss_trace[0]["loss"] / 1e6)
        self.assertEqual(fitted.loss_trace[-1]["iteration"], fitted.iterations)

    def test_starved_budget_reports_unconverged_rather_than_a_fit(self):
        problem = inverse.load_problem(FIXTURES / "unconverged-task")
        fitted = problem.solve()
        self.assertFalse(fitted.converged)
        self.assertEqual(fitted.iterations, 5)
        self.assertEqual(convergence.refusal_reason(fitted.convergence),
                         convergence.REFUSAL_UNCONVERGED_SWEEP)

    def test_plain_gradient_descent_also_fits_a_single_decay(self):
        times = [0.0, 1.0, 2.0, 3.0, 5.0]
        values = [2.0 * math.exp(-t / 1.0) for t in times]
        config = inverse.OptimiserConfig(name="gradient-descent", learning_rate=0.5,
                                         max_iterations=20000, gtol=1e-8, trace_every=500)
        fitted = inverse.fit(inverse.MultiExponential(terms=1), times, values,
                             {"a": [1.0], "tau": [2.0]}, optimiser=config)
        self.assertTrue(fitted.converged, fitted.convergence)
        self.assertLess(abs(fitted.parameters["a"][0] - 2.0) / 2.0, 1e-4)
        self.assertLess(abs(fitted.parameters["tau"][0] - 1.0), 1e-4)


class InverseRunTests(unittest.TestCase):
    def setUp(self):
        (ROOT / ".tmp-test").mkdir(exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(dir=ROOT / ".tmp-test"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, fixture):
        code = cli_main(["inverse", str(FIXTURES / fixture), "--out", str(self.tmp / "runs")])
        run_dirs = sorted((self.tmp / "runs").glob("*/*"))
        return code, run_dirs

    def test_run_records_the_fit_its_convergence_block_and_its_loss_trace(self):
        code, run_dirs = self._run("recovery-task")
        self.assertEqual(code, 0)
        run_dir = run_dirs[-1]
        manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["run_schema"], convergence.RUN_SCHEMA)
        records = _events(run_dir)

        problem = _event(records, "inverse_problem")["payload"]
        self.assertEqual(problem["model"]["kind"], inverse.MODEL_MULTI_EXPONENTIAL)
        self.assertEqual(problem["observations"], 21)

        fitted = _event(records, "model_fit")["payload"]
        self.assertTrue(fitted["convergence"]["converged"])
        self.assertEqual(convergence.validate_convergence_block(fitted["convergence"]), [])

        evaluation = _event(records, "sealed_evaluation")["payload"]
        self.assertTrue(evaluation["sealed"])
        self.assertTrue(evaluation["convergence"]["converged"])
        self.assertEqual(evaluation["convergence"], fitted["convergence"])
        self.assertAlmostEqual(evaluation["score"], -fitted["residual"], places=9)

        attached = _event(records, "evidence_attached")["payload"]
        self.assertEqual(attached["file"], "evidence/loss_trace.json")
        trace = json.loads((run_dir / "evidence" / "loss_trace.json").read_text(encoding="utf-8"))
        self.assertEqual(trace["schema"], inverse.FIT_SCHEMA)
        self.assertEqual(len(trace["loss_trace"]), trace["trace_entries"])
        self.assertEqual(trace["loss_trace"][-1]["iteration"], fitted["iterations"])

        report = verify_run(run_dir)
        self.assertTrue(report.ok, report.to_dict()["errors"])
        self.assertEqual(report.evidence, "verified")

    def test_unconverged_fit_is_refused_with_the_named_reason(self):
        code, run_dirs = self._run("unconverged-task")
        self.assertEqual(code, 3)
        run_dir = run_dirs[-1]
        records = _events(run_dir)
        refused = _event(records, "evaluator_refused")["payload"]
        self.assertEqual(refused["reason"], "unconverged-sweep")
        self.assertIsNone(refused["score"])
        self.assertFalse(refused["convergence"]["converged"])
        self.assertEqual(refused["convergence"]["iterations"], 5)
        self.assertIsNone(_event(records, "sealed_evaluation"))
        self.assertTrue(verify_run(run_dir).ok)

    def test_a_problem_that_cannot_be_fit_is_rejected_before_a_run(self):
        broken = self.tmp / "broken-task"
        shutil.copytree(FIXTURES / "recovery-task", broken)
        problem = json.loads((broken / "inverse.json").read_text(encoding="utf-8"))
        problem["optimiser"]["learning_rate"] = -1.0
        (broken / "inverse.json").write_text(json.dumps(problem), encoding="utf-8")
        code = cli_main(["inverse", str(broken), "--out", str(self.tmp / "runs")])
        self.assertEqual(code, 1)
        self.assertEqual(sorted((self.tmp / "runs").glob("*/*")), [])


if __name__ == "__main__":
    unittest.main()
