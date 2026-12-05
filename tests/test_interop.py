import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from science_kit.interop import export_metriq_record, import_sakana_task

HAS_CRYPTO = None  # resolved lazily in signing tests
from science_kit.task import _clean_env, check_conformance, load_task


class EnvAllowlistTests(unittest.TestCase):
    def test_secrets_dropped_safe_vars_kept(self):
        keys = {"MY_SECRET_TOKEN": "x", "PRIVATE_KEY": "y", "AWS_ACCESS_KEY_ID": "z",
                "CREDENTIAL": "w", "AUTHOR_NAME": "v"}
        old = {k: os.environ.get(k) for k in keys}
        os.environ.update(keys)
        try:
            env = _clean_env()
            for k in keys:
                self.assertNotIn(k, env)
            self.assertIn("PATH", env)
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


class SakanaImportTests(unittest.TestCase):
    def setUp(self):
        (ROOT / ".tmp-test").mkdir(exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(dir=ROOT / ".tmp-test"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _make_sakana_style(self) -> Path:
        src = self.tmp / "sakana-task"
        (src / "program_0").mkdir(parents=True)
        (src / "task.md").write_text("# sakana-style task\n", encoding="utf-8")
        (src / "program_0" / "main.py").write_text('print("2.0")\n', encoding="utf-8")
        (src / "evaluate.py").write_text(
            "import json, subprocess, sys\n"
            "from pathlib import Path\n"
            "p = subprocess.run([sys.executable, str(Path(sys.argv[1]) / 'main.py')],"
            " capture_output=True, text=True, timeout=30)\n"
            "if p.returncode != 0:\n"
            "    print(json.dumps({'score': 0.0})); raise SystemExit(2)\n"
            "print(json.dumps({'score': float(p.stdout.strip())}))\n", encoding="utf-8")
        return src

    def test_import_then_conformance_passes(self):
        src = self._make_sakana_style()
        dest = import_sakana_task(src, self.tmp / "imported-task")
        task = load_task(dest)
        self.assertEqual(task.spec.task_id, "imported-task")
        report = check_conformance(task)
        self.assertTrue(report.passed, report.errors)
        self.assertEqual(report.baseline_score, 2.0)


class PackSigningTests(unittest.TestCase):
    def test_sign_verify_and_tamper(self):
        import importlib.util

        if importlib.util.find_spec("cryptography") is None:
            self.skipTest("cryptography not installed")
        from science_kit import signing
        from science_kit.problems import ProblemRecord, sign_record, verify_record

        priv_pem, pub_pem = signing.generate_keypair()
        record = ProblemRecord(id="x", title="T", domain="d", task_dir="examples/x",
                               metric="score", direction="maximize")
        sign_record(record, signing.load_private(priv_pem))
        pub = signing.load_public(pub_pem)
        self.assertTrue(verify_record(record, pub))
        record.title = "tampered"
        self.assertFalse(verify_record(record, pub))


class MetriqExportTests(unittest.TestCase):
    def setUp(self):
        (ROOT / ".tmp-test").mkdir(exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(dir=ROOT / ".tmp-test"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_export_record_from_run(self):
        from science_kit.loop import run_loop

        result = run_loop(ROOT / "examples" / "quantum-grover", "grover",
                          self.tmp / "runs", key=b"k", max_steps=4)
        record = export_metriq_record(result["run_dir"])
        self.assertEqual(record["task"], "quantum-grover")
        self.assertTrue(record["provenance"]["chain_verified"])
        self.assertIsNotNone(record["metrics"]["best_score"])


if __name__ == "__main__":
    unittest.main()
