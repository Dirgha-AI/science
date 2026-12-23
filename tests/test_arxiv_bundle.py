"""SCI-11: an arXiv bundle whose figures are hashed and whose claims cite runs.

The bundle is an argument plus its evidence. These tests pin the two refusals
that matter (a claim with no run id, a figure missing from the manifest), the
tamper path (a figure altered after hashing fails verification), and the trace a
reader is supposed to follow: claim -> run id -> envelope manifest digest.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dirgha_science import bundle
from dirgha_science.cli import main as cli_main
from dirgha_science.task import canonical_json, sha256_bytes

MAIN_TEX = r"""\documentclass[11pt]{article}
\usepackage{graphicx}
\usepackage{dirgha-claims}
\title{Sealed evaluators on a demo task}
\begin{document}
\maketitle
\begin{abstract}We report one sealed evaluation and its convergence sweep.\end{abstract}
\input{sections/results}
\input{evidence}
\end{document}
"""

RESULTS_TEX = r"""\section{Results}
The sealed evaluator scored 0.91 on the demo task\claimref{c1}.
Figure~\ref{fig:score} shows the sweep that produced it\claimref{c2}.
\begin{figure}[t]
  \centering
  \includegraphics[width=\linewidth]{figures/fig1}
  \caption{Residual against sweep index.}
  \label{fig:score}
\end{figure}
"""


def _write_run(runs_root: Path, run_id: str, *, task_id: str = "demo-task",
               score: float = 0.91, scheme: str = "unsigned-dev") -> Path:
    """A hand-written v1 envelope, exactly the shape ``verify_run`` re-hashes."""
    run_dir = runs_root / run_id
    (run_dir / "attempts").mkdir(parents=True, exist_ok=True)
    (run_dir / "evidence").mkdir()
    (run_dir / "paper").mkdir()
    manifest = {
        "task_id": task_id,
        "task_version": "0.1.0",
        "task_sha256": "0" * 64,
        "evaluator_sha256": "1" * 64,
        "spec_sha256": "2" * 64,
        "agent": "none/baseline",
        "model": "none",
        "dirgha_science_version": "0.1.0",
        "created_at": "2026-12-23T00:00:00+00:00",
    }
    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    genesis = sha256_bytes(canonical_json(manifest))
    event = {
        "seq": 0,
        "ts": "2026-12-23T00:00:01+00:00",
        "type": "sealed_evaluation",
        "payload": {"program": "program_0", "score": score, "exit_code": 0, "sealed": True},
        "prev_hash": genesis,
    }
    event["hash"] = sha256_bytes(canonical_json(event))
    (run_dir / "events.jsonl").write_text(json.dumps(event, sort_keys=True) + "\n", encoding="utf-8")
    receipt = {
        "task_id": task_id,
        "manifest_sha256": genesis,
        "head_hash": event["hash"],
        "last_seq": 0,
        "scheme": scheme,
        "signature": None,
        "issued_at": "2026-12-23T00:00:02+00:00",
    }
    (run_dir / "receipt.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return run_dir


def _spec(**overrides):
    spec = {
        "schema": bundle.SPEC_SCHEMA,
        "title": "Sealed evaluators on a demo task",
        "version": "0.1.0",
        "authors": [{"name": "Salik Shah", "affiliation": "Dirgha"}],
        "abstract": "One sealed evaluation, its convergence sweep, and the run behind both.",
        "arxiv": {"primary_category": "cs.SE", "categories": ["cs.SE"]},
        "paper": {"main": "main.tex"},
        "runs_root": "runs",
        "figures": [
            {"path": "figures/fig1.pdf", "caption": "Residual against sweep index.",
             "run_id": "run-a1"},
        ],
        "claims": [
            {"claim_id": "c1", "text": "The sealed evaluator scored 0.91.",
             "run_id": "run-a1", "locator": "results"},
            {"claim_id": "c2", "text": "The sweep converged.", "run_id": "run-a1",
             "figure": "figures/fig1.pdf", "locator": "results"},
        ],
    }
    spec.update(overrides)
    return spec


class BundleFixture:
    """A manuscript, a figure, a run envelope and a spec on disk."""

    def __init__(self, root: Path, spec: dict | None = None):
        self.root = root
        self.manuscript = root
        (root / "sections").mkdir(parents=True, exist_ok=True)
        (root / "figures").mkdir(parents=True, exist_ok=True)
        (root / "main.tex").write_text(MAIN_TEX, encoding="utf-8")
        (root / "sections" / "results.tex").write_text(RESULTS_TEX, encoding="utf-8")
        (root / "figures" / "fig1.pdf").write_bytes(b"%PDF-1.4\n% figure placeholder\n")
        _write_run(root / "runs", "run-a1")
        self.spec = spec if spec is not None else _spec()
        self.spec_path = root / "bundle.json"
        self.spec_path.write_text(json.dumps(self.spec, indent=2) + "\n", encoding="utf-8")

    @property
    def out(self) -> Path:
        return self.root / "out"


class BuildAndVerifyTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.fx = BundleFixture(Path(self._tmp.name))

    def test_bundle_builds_and_manifest_verifies(self):
        manifest = bundle.build_bundle(self.fx.spec_path, self.fx.out)

        self.assertEqual(manifest["schema"], bundle.BUNDLE_SCHEMA)
        self.assertTrue(manifest["body_sha256"])
        for name in ("main.tex", "figures/fig1.pdf", "evidence.tex", "CITATION.cff",
                     "arxiv-metadata.json", "manifest.json", "dirgha-claims.sty"):
            self.assertTrue((self.fx.out / name).is_file(), name)

        figure = manifest["figures"][0]
        self.assertEqual(figure["path"], "figures/fig1.pdf")
        self.assertEqual(
            figure["sha256"],
            sha256_bytes((self.fx.out / "figures" / "fig1.pdf").read_bytes()),
        )

        run = manifest["runs"][0]
        receipt = json.loads((self.fx.root / "runs" / "run-a1" / "receipt.json").read_text())
        self.assertEqual(run["run_id"], "run-a1")
        self.assertEqual(run["envelope_manifest_sha256"], receipt["manifest_sha256"])
        self.assertEqual(run["receipt_head_hash"], receipt["head_hash"])
        self.assertEqual(run["trust"], "chain-only")

        for claim in manifest["claims"]:
            self.assertEqual(claim["run_id"], "run-a1")
            self.assertEqual(claim["run_manifest_sha256"], receipt["manifest_sha256"])
            self.assertEqual(claim["run_receipt_head_hash"], receipt["head_hash"])

        result = bundle.verify_bundle(self.fx.out)
        self.assertTrue(result.ok, result.errors)
        self.assertEqual(result.errors, [])

        written = json.loads((self.fx.out / "manifest.json").read_text())
        self.assertEqual(written["body_sha256"], manifest["body_sha256"])

    def test_manuscript_copy_excludes_spec_and_runs(self):
        bundle.build_bundle(self.fx.spec_path, self.fx.out)
        self.assertFalse((self.fx.out / "bundle.json").exists())
        self.assertFalse((self.fx.out / "runs").exists())

    def test_evidence_table_names_the_run_and_digest(self):
        manifest = bundle.build_bundle(self.fx.spec_path, self.fx.out)
        table = (self.fx.out / "evidence.tex").read_text(encoding="utf-8")
        self.assertIn("run-a1", table)
        digest_prefix = manifest["runs"][0]["envelope_manifest_sha256"][:16]
        self.assertIn(digest_prefix, table)

    def test_citation_and_metadata_sidecars(self):
        bundle.build_bundle(self.fx.spec_path, self.fx.out)
        cff = (self.fx.out / "CITATION.cff").read_text(encoding="utf-8")
        self.assertTrue(cff.startswith("cff-version: 1.2.0"))
        self.assertIn('family-names: "Shah"', cff)
        self.assertIn('given-names: "Salik"', cff)
        metadata = json.loads((self.fx.out / "arxiv-metadata.json").read_text())
        self.assertEqual(metadata["status"], "stub")
        self.assertIsNone(metadata["doi"])
        self.assertEqual(metadata["primary_category"], "cs.SE")

    def test_cli_build_then_verify(self):
        self.assertEqual(cli_main(["bundle", "build", str(self.fx.spec_path),
                                   "--out", str(self.fx.out)]), 0)
        self.assertEqual(cli_main(["bundle", "verify", str(self.fx.out)]), 0)


class TamperTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.fx = BundleFixture(Path(self._tmp.name))
        bundle.build_bundle(self.fx.spec_path, self.fx.out)

    def test_figure_altered_after_hashing_fails(self):
        figure = self.fx.out / "figures" / "fig1.pdf"
        figure.write_bytes(figure.read_bytes() + b"% swapped after hashing\n")
        result = bundle.verify_bundle(self.fx.out)
        self.assertFalse(result.ok)
        self.assertIn("figure-hash-mismatch: figures/fig1.pdf", result.errors)
        self.assertEqual(cli_main(["bundle", "verify", str(self.fx.out)]), 4)

    def test_manuscript_altered_after_hashing_fails(self):
        main = self.fx.out / "main.tex"
        main.write_text(main.read_text(encoding="utf-8") + "\n% edited after the build\n",
                        encoding="utf-8")
        result = bundle.verify_bundle(self.fx.out)
        self.assertFalse(result.ok)
        self.assertIn("source-hash-mismatch: main.tex", result.errors)

    def test_claim_digest_edited_in_manifest_fails(self):
        path = self.fx.out / "manifest.json"
        manifest = json.loads(path.read_text())
        manifest["claims"][0]["run_manifest_sha256"] = "0" * 64
        path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        result = bundle.verify_bundle(self.fx.out)
        self.assertFalse(result.ok)
        self.assertTrue(
            any(error.startswith("manifest-hash-mismatch") for error in result.errors),
            result.errors,
        )

    def test_run_edited_after_the_build_fails_when_runs_root_is_given(self):
        events = self.fx.root / "runs" / "run-a1" / "events.jsonl"
        events.write_text(events.read_text(encoding="utf-8").replace("0.91", "0.99"),
                          encoding="utf-8")
        self.assertTrue(bundle.verify_bundle(self.fx.out).ok)
        result = bundle.verify_bundle(self.fx.out, runs_root=self.fx.root / "runs")
        self.assertFalse(result.ok)
        self.assertTrue(any("run-a1" in error for error in result.errors), result.errors)


class RefusalTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def _build(self, spec: dict, *, mutate_fixture=None):
        fx = BundleFixture(self.root, spec)
        if mutate_fixture is not None:
            mutate_fixture(fx)
        with self.assertRaises(bundle.BundleRefused) as caught:
            bundle.build_bundle(fx.spec_path, fx.out)
        self.assertFalse(fx.out.exists(), "a refused build must not write a bundle")
        self.assertFalse(list(self.root.glob(".bundle-build-*")), "staging must be cleaned up")
        return caught.exception.refusals

    def test_claim_without_run_id_is_refused(self):
        spec = _spec()
        del spec["claims"][1]["run_id"]
        refusals = self._build(spec)
        self.assertTrue(
            any(r.startswith("claim-without-run-id: c2") for r in refusals), refusals
        )

    def test_blank_run_id_is_refused(self):
        spec = _spec()
        spec["claims"][0]["run_id"] = "   "
        refusals = self._build(spec)
        self.assertTrue(
            any(r.startswith("claim-without-run-id: c1") for r in refusals), refusals
        )

    def test_figure_missing_from_manifest_is_refused(self):
        def add_unlisted_figure(fx):
            (fx.root / "figures" / "fig2.pdf").write_bytes(b"%PDF-1.4\nsecond\n")
            results = fx.root / "sections" / "results.tex"
            results.write_text(
                results.read_text(encoding="utf-8")
                + r"\includegraphics[width=\linewidth]{figures/fig2.pdf}" + "\n",
                encoding="utf-8",
            )
        refusals = self._build(_spec(), mutate_fixture=add_unlisted_figure)
        self.assertTrue(
            any(r.startswith("figure-not-in-manifest: figures/fig2.pdf") for r in refusals),
            refusals,
        )

    def test_declared_figure_absent_on_disk_is_refused(self):
        spec = _spec()
        spec["figures"].append({"path": "figures/fig9.pdf", "caption": "never written"})
        refusals = self._build(spec)
        self.assertIn("figure-missing: figures/fig9.pdf", refusals)

    def test_claim_the_manuscript_never_marks_is_refused(self):
        spec = _spec()
        spec["claims"].append({"claim_id": "c3", "text": "unmarked", "run_id": "run-a1"})
        refusals = self._build(spec)
        self.assertTrue(
            any(r.startswith("claim-not-cited-in-manuscript: c3") for r in refusals), refusals
        )

    def test_marker_without_a_claim_is_refused(self):
        def add_stray_marker(fx):
            results = fx.root / "sections" / "results.tex"
            results.write_text(
                results.read_text(encoding="utf-8") + r"Unexplained number\claimref{c9}." + "\n",
                encoding="utf-8",
            )
        refusals = self._build(_spec(), mutate_fixture=add_stray_marker)
        self.assertTrue(
            any(r.startswith("claim-ref-undefined: c9") for r in refusals), refusals
        )

    def test_run_that_does_not_exist_is_refused(self):
        spec = _spec()
        spec["claims"][0]["run_id"] = "run-missing"
        refusals = self._build(spec)
        self.assertTrue(
            any(r.startswith("run-not-found: run-missing") and "c1" in r for r in refusals),
            refusals,
        )

    def test_tampered_run_envelope_is_refused(self):
        def tamper_run(fx):
            path = fx.root / "runs" / "run-a1" / "manifest.json"
            manifest = json.loads(path.read_text())
            manifest["task_id"] = "a-different-task"
            path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        refusals = self._build(_spec(), mutate_fixture=tamper_run)
        self.assertTrue(
            any(r.startswith("run-unverified: run-a1") for r in refusals), refusals
        )

    def test_missing_manuscript_is_refused(self):
        spec = _spec(paper={"main": "nope.tex"})
        refusals = self._build(spec)
        self.assertIn("manuscript-missing: nope.tex (paper.main, relative to the manuscript root)",
                      refusals)

    def test_existing_output_is_refused_without_overwrite(self):
        fx = BundleFixture(self.root, _spec())
        bundle.build_bundle(fx.spec_path, fx.out)
        with self.assertRaises(bundle.BundleRefused) as caught:
            bundle.build_bundle(fx.spec_path, fx.out)
        self.assertTrue(any(r.startswith("output-exists") for r in caught.exception.refusals))
        rebuilt = bundle.build_bundle(fx.spec_path, fx.out, overwrite=True)
        self.assertTrue(bundle.verify_bundle(fx.out).ok)
        self.assertEqual(rebuilt["schema"], bundle.BUNDLE_SCHEMA)

    def test_cli_refusal_exit_code_and_named_reasons(self):
        spec = _spec()
        del spec["claims"][0]["run_id"]
        fx = BundleFixture(self.root, spec)
        code = cli_main(["bundle", "build", str(fx.spec_path), "--out", str(fx.out)])
        self.assertEqual(code, 4)


if __name__ == "__main__":
    unittest.main()
