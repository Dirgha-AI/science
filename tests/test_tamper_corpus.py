"""Tamper corpus: every tampered run record must get its expected verdict."""
import importlib.util
import json
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS_DIR = ROOT / "benchmarks" / "tamper-corpus"


def _load_runner():
    spec = importlib.util.spec_from_file_location(
        "tamper_corpus_runner", CORPUS_DIR / "run_corpus.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_corpus_all_cases_match_expected():
    runner = _load_runner()
    (ROOT / ".tmp-test").mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=ROOT / ".tmp-test"))
    try:
        report = runner.run_corpus(work_dir=work)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    summary = report["summary"]
    assert summary["passed"] is True, [
        (item["id"], item["expected"], item["actual"])
        for item in report["cases"] if not item["matched"]
    ]
    assert summary["total"] == summary["matched"] == len(report["cases"])
    assert summary["mismatched"] == 0


def test_committed_results_are_current():
    runner = _load_runner()
    committed = json.loads((CORPUS_DIR / "results.json").read_text(encoding="utf-8"))
    (ROOT / ".tmp-test").mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=ROOT / ".tmp-test"))
    try:
        fresh = runner.run_corpus(work_dir=work)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    assert committed == fresh, "benchmarks/tamper-corpus/results.json is stale; re-run with --write"


def test_cases_json_matches_mutations():
    runner = _load_runner()
    cases = runner.load_cases()
    ids = [case["id"] for case in cases]
    assert len(ids) == len(set(ids))
    assert set(ids) == set(runner.MUTATIONS)
