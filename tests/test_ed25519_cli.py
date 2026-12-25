"""Ed25519 signing in the science-kit CLI: keygen, run, verify, trust store."""
import contextlib
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dirgha_science import cli, signing
from dirgha_science.receipts import derive_key_id
from dirgha_science.trust_store import TrustStore

HAS_CRYPTO = importlib.util.find_spec("cryptography") is not None
EXAMPLE = ROOT / "examples" / "circpack-mini"


def run_cli(argv: list[str]) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = cli.main(argv)
    return rc, out.getvalue()


@unittest.skipUnless(HAS_CRYPTO, "cryptography not installed")
class Ed25519CliTests(unittest.TestCase):
    def setUp(self):
        (ROOT / ".tmp-test").mkdir(exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(dir=ROOT / ".tmp-test"))
        self.keys = self.tmp / "keys"
        rc, out = run_cli(["keygen", "--out-dir", str(self.keys)])
        self.assertEqual(rc, 0, out)
        self.keygen = json.loads(out)
        self.priv_file = Path(self.keygen["private_key"])
        self.pub_file = Path(self.keygen["public_key"])

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, name: str = "runs", extra: list[str] | None = None) -> Path:
        out_dir = self.tmp / name
        rc, out = run_cli(["run", str(EXAMPLE), "--out", str(out_dir),
                           "--agent", "test", "--model", "none",
                           "--ed25519-key-file", str(self.priv_file), *(extra or [])])
        self.assertEqual(rc, 0, out)
        payload = json.loads(out)
        self.assertEqual(payload["scheme"], "ed25519-v1")
        return Path(payload["run_dir"])

    def test_keygen_writes_pem_and_refuses_overwrite(self):
        self.assertTrue(self.priv_file.read_bytes().startswith(b"-----BEGIN PRIVATE KEY-----"))
        self.assertTrue(self.pub_file.read_bytes().startswith(b"-----BEGIN PUBLIC KEY-----"))
        pub = signing.load_public(self.pub_file.read_bytes())
        self.assertEqual(self.keygen["key_id"], derive_key_id(pub))
        self.assertEqual(self.keygen["scheme"], "ed25519-v1")

        rc, out = run_cli(["keygen", "--out-dir", str(self.keys)])
        self.assertEqual(rc, 1)
        self.assertIn("refusing to overwrite", out)
        rc, out = run_cli(["keygen", "--out-dir", str(self.keys), "--force"])
        self.assertEqual(rc, 0, out)
        self.assertNotEqual(json.loads(out)["key_id"], self.keygen["key_id"])

    def test_run_and_verify_with_ed25519_cli(self):
        run_dir = self._run()
        rc, out = run_cli(["verify", str(run_dir), "--pub-key-file", str(self.pub_file),
                           "--task-dir", str(EXAMPLE)])
        self.assertEqual(rc, 0, out)
        report = json.loads(out)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["trust"], "ed25519-verified")
        self.assertEqual(report["seal"], "verified")

        # A different public key must not verify the receipt.
        other_keys = self.tmp / "other-keys"
        self.assertEqual(run_cli(["keygen", "--out-dir", str(other_keys)])[0], 0)
        rc, out = run_cli(["verify", str(run_dir),
                           "--pub-key-file", str(other_keys / "ed25519_public.pem")])
        self.assertEqual(rc, 1)
        self.assertIn("ed25519 signature invalid", out)

        # The same key resolves through a trust store by key_id.
        store = TrustStore()
        store.add_key(self.keygen["key_id"], signing.load_public(self.pub_file.read_bytes()))
        store_path = self.tmp / "trust-store.json"
        store.save(store_path)
        rc, out = run_cli(["verify", str(run_dir), "--trust-store", str(store_path)])
        self.assertEqual(rc, 0, out)
        report = json.loads(out)
        self.assertEqual(report["trust"], "ed25519-verified")
        self.assertEqual(report["key_id"], self.keygen["key_id"])

    def test_run_refuses_both_key_flags(self):
        hmac_key = self.tmp / "hmac.key"
        hmac_key.write_bytes(b"hmac-key")
        rc, out = run_cli(["run", str(EXAMPLE), "--out", str(self.tmp / "both"),
                           "--key-file", str(hmac_key),
                           "--ed25519-key-file", str(self.priv_file)])
        self.assertEqual(rc, 2)
        self.assertIn("not both", out)

    def test_verify_rejects_tampered_receipt_metadata(self):
        run_dir = self._run()
        for field, value in (("issued_at", "2000-01-01T00:00:00+00:00"),
                             ("task_id", "other-task")):
            with self.subTest(field=field):
                case = self.tmp / f"tamper-{field}"
                shutil.copytree(run_dir, case)
                receipt_path = case / "receipt.json"
                receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
                receipt[field] = value
                receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n",
                                        encoding="utf-8")
                rc, out = run_cli(["verify", str(case), "--pub-key-file", str(self.pub_file)])
                self.assertEqual(rc, 1, out)
                self.assertFalse(json.loads(out)["ok"])

    def test_verify_rejects_tampered_embedded_evaluator(self):
        run_dir = self._run()
        (run_dir / "sealed" / "evaluate.py").write_text(
            (run_dir / "sealed" / "evaluate.py").read_text(encoding="utf-8") + "\n# tamper\n",
            encoding="utf-8")
        rc, out = run_cli(["verify", str(run_dir), "--pub-key-file", str(self.pub_file)])
        self.assertEqual(rc, 1, out)
        report = json.loads(out)
        self.assertEqual(report["seal"], "failed")
        self.assertTrue(any("seal mismatch" in e for e in report["errors"]), report["errors"])

    def test_import_robin_with_ed25519_key(self):
        src = self.tmp / "robin"
        src.mkdir()
        (src / "ranking.csv").write_text("candidate,score\nalpha,0.9\nbeta,0.4\n",
                                         encoding="utf-8")
        out_dir = self.tmp / "robin-runs"
        rc, out = run_cli(["import-robin", str(src), "--out", str(out_dir),
                           "--ed25519-key-file", str(self.priv_file)])
        self.assertEqual(rc, 0, out)
        result = json.loads(out)
        self.assertTrue(result["verified"])
        receipt = json.loads((Path(result["run_dir"]) / "receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(receipt["scheme"], "ed25519-v1")


if __name__ == "__main__":
    unittest.main()
