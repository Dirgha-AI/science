#!/usr/bin/env python3
"""Tamper corpus for Dirgha Science run records.

Builds a small sealed task, produces clean HMAC and Ed25519 runs (plus a loop
run with several evidence files, an unsigned run, a legacy run and canonical /
legacy receipts), then derives one tampered copy per case and runs the offline
verifier against it. Every case carries an expected verdict in ``cases.json``;
the corpus passes only when every actual verdict matches its expectation.

Usage:
    python3 benchmarks/tamper-corpus/run_corpus.py            # run + summary
    python3 benchmarks/tamper-corpus/run_corpus.py --write    # also write results.json/results.md
    python3 benchmarks/tamper-corpus/run_corpus.py --json     # print full JSON report

No network, no wall-clock timestamps or absolute paths in the report, so a run
at the same commit is byte-identical.
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import copy
import hashlib
import io
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from dirgha_science import cli, signing  # noqa: E402
from dirgha_science.envelope import RunEnvelope, verify_run  # noqa: E402
from dirgha_science.loop import run_loop  # noqa: E402
from dirgha_science.receipts import (  # noqa: E402
    ReplayGuard,
    derive_key_id,
    sign_receipt,
    verify_for_ingest,
    verify_receipt,
)
from dirgha_science.task import canonical_json, load_task, sha256_bytes  # noqa: E402
from dirgha_science.trust_store import TrustStore  # noqa: E402

CORPUS_SCHEMA = "dirgha.tamper-corpus/v1"
RESULTS_SCHEMA = "dirgha.tamper-corpus-results/v1"
HMAC_KEY = b"tamper-corpus-hmac-key-not-a-secret"
VECTORS = ROOT / "tests" / "fixtures" / "receipts" / "vectors.json"

EVALUATOR = '''import sys
from pathlib import Path
print('{"score": %s}' % float((Path(sys.argv[1]) / "main.py").read_text().strip()))
'''
SPEC = {
    "task_id": "mini",
    "version": "0.1.0",
    "metric": "score",
    "direction": "maximize",
    "budgets": {"tokens": 0, "usd": 0.0, "wallclock_s": 60},
    "seeds": [1],
    "policy_ref": None,
    "trusted": True,
}
EVIDENCE = '{"a": 1, "b": 2, "c": 3}\n'
_HEX_RE = re.compile(r"\b[0-9a-f]{12,64}\b")


def make_task(base: Path) -> Path:
    task = base / "mini"
    (task / "program_0").mkdir(parents=True)
    (task / "broken_program").mkdir(parents=True)
    (task / "task.md").write_text("# mini task\n", encoding="utf-8")
    (task / "spec.json").write_text(json.dumps(SPEC, indent=2) + "\n", encoding="utf-8")
    (task / "evaluate.py").write_text(EVALUATOR, encoding="utf-8")
    (task / "program_0" / "main.py").write_text("1.0\n", encoding="utf-8")
    (task / "broken_program" / "main.py").write_text("0.0\n", encoding="utf-8")
    (task / "evidence.json").write_text(EVIDENCE, encoding="utf-8")
    return task


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _read_events(run: Path) -> list[dict]:
    return [json.loads(line) for line in
            (run / "events.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_events(run: Path, events: list[dict]) -> None:
    (run / "events.jsonl").write_text(
        "\n".join(json.dumps(event, sort_keys=True) for event in events) + "\n",
        encoding="utf-8")


def _flip_hex(value: str) -> str:
    first = "0" if value[0] != "0" else "1"
    return first + value[1:]


def _normalize(text: str, work: Path) -> str:
    text = text.replace(str(work), "<work>")
    return _HEX_RE.sub("<hash>", text)


class Corpus:
    """Builds the clean base artifacts once; each case copies what it mutates."""

    def __init__(self, work: Path):
        self.work = work
        self.task = make_task(work / "task")
        self.keys = work / "keys"
        self.keys.mkdir(parents=True)
        self.hmac_key = HMAC_KEY
        self.hmac_key_file = self.keys / "hmac.key"
        self.hmac_key_file.write_bytes(HMAC_KEY)

        priv_pem, pub_pem = signing.generate_keypair()
        self.ed_priv = signing.load_private(priv_pem)
        self.ed_pub = signing.load_public(pub_pem)
        self.ed_priv_file = self.keys / "ed25519_private.pem"
        self.ed_pub_file = self.keys / "ed25519_public.pem"
        self.ed_priv_file.write_bytes(priv_pem)
        self.ed_pub_file.write_bytes(pub_pem)
        other_priv_pem, other_pub_pem = signing.generate_keypair()
        self.other_priv = signing.load_private(other_priv_pem)
        self.other_pub = signing.load_public(other_pub_pem)
        self.other_pub_file = self.keys / "other_public.pem"
        self.other_pub_file.write_bytes(other_pub_pem)

        self.key_id = derive_key_id(self.ed_pub)
        self.store = TrustStore()
        self.store.add_key(self.key_id, self.ed_pub)
        self.store_path = work / "trust-store.json"
        self.store.save(self.store_path)
        self.revoked_store = TrustStore()
        self.revoked_store.add_key(self.key_id, self.ed_pub)
        self.revoked_store.revoke(self.key_id, at="2026-12-25T00:00:00Z",
                                  reason="corpus revoked key")
        self.revoked_store_path = work / "revoked-store.json"
        self.revoked_store.save(self.revoked_store_path)

        self.hmac_run = self._cli_run("runs-hmac", ["--key-file", str(self.hmac_key_file)])
        self.ed_run = self._cli_run("runs-ed25519", ["--ed25519-key-file", str(self.ed_priv_file)])
        self.other_run = self._cli_run("runs-other", ["--key-file", str(self.hmac_key_file)],
                                       agent="corpus-other")
        self.loop_run = self._loop_run()
        self.unsigned_run = self._unsigned_run()
        self.legacy_run = self._legacy_run()

        self.canonical = sign_receipt(
            {"run_id": "corpus-run-1", "score": 1.0, "task_id": "mini"},
            self.ed_priv, key_id=self.key_id, kind="run-record",
            nonce="00112233445566778899aabbccddeeff",
            issued_at="2026-12-25T00:00:00Z")
        self.vectors = _read_json(VECTORS)
        self.vector_store = TrustStore.from_dict(self.vectors["trust_store"])
        self.vector_hmac_key = self.vectors["hmac_key"].encode("ascii")

    def _cli_run(self, out_name: str, flags: list[str], agent: str = "corpus") -> Path:
        out = self.work / out_name
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cli.main(["run", str(self.task), "--out", str(out),
                           "--agent", agent, "--model", "none", *flags])
        if rc != 0:
            raise RuntimeError(f"base run failed ({out_name}): {buf.getvalue()}")
        return next(out.glob("mini/*"))

    def _loop_run(self) -> Path:
        script = self.work / "agent.py"
        script.write_text("from pathlib import Path\nPath('main.py').write_text('1.0\\n')\n",
                          encoding="utf-8")
        result = run_loop(self.task, "command", self.work / "runs-loop", key=HMAC_KEY,
                          max_steps=1, agent_command=f"{sys.executable} {script}")
        if not result.get("verified"):
            raise RuntimeError(f"loop base run failed: {result}")
        return Path(result["run_dir"])

    def _unsigned_run(self) -> Path:
        run = self.work / "runs-unsigned" / "mini" / "forged"
        env = RunEnvelope(run, load_task(self.task), agent="attacker", model="x")
        env.record("sealed_evaluation", {"program": "program_0", "score": 999.0,
                                         "exit_code": 0, "sealed": True})
        env.write_receipt(key=None)
        return run

    def _legacy_run(self) -> Path:
        run = self.work / "runs-legacy" / "mini" / "legacy"
        env = RunEnvelope(run, load_task(self.task), agent="legacy", model="x",
                          seal_evaluator=False)
        env.record("sealed_evaluation", {"program": "program_0", "score": 1.0,
                                         "exit_code": 0, "sealed": True})
        env.write_receipt(key=HMAC_KEY)
        return run

    def copy_run(self, src: Path, name: str) -> Path:
        dest = self.work / "cases" / name
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(src, dest)
        return dest

    def copy_task(self, name: str) -> Path:
        dest = self.work / "cases" / name / "task"
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(self.task, dest)
        return dest


def _verdict(report, work: Path, exit_code: int | None = None) -> dict:
    data = {
        "ok": report.ok,
        "trust": report.trust,
        "seal": report.seal,
        "evidence": report.evidence,
        "errors": [_normalize(err, work) for err in report.errors],
    }
    if report.key_id is not None:
        data["key_id"] = "<key_id>"
    if exit_code is not None:
        data["exit_code"] = exit_code
    return data


def _receipt_verdict(result) -> dict:
    return {"ok": result.ok, "reason": result.reason, "format": result.format,
            "trust": result.trust}


def _cli_verdict(argv: list[str], work: Path) -> dict:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cli.main(argv)
    return {"exit_code": rc, "stdout": _normalize(buf.getvalue(), work)}


# --- clean controls ---------------------------------------------------------


def clean_hmac_run(c: Corpus) -> dict:
    return _verdict(verify_run(c.hmac_run, key=c.hmac_key, task_dir=c.task), c.work)


def clean_ed25519_run(c: Corpus) -> dict:
    return _verdict(verify_run(c.ed_run, public_key=c.ed_pub, task_dir=c.task), c.work)


def clean_ed25519_trust_store(c: Corpus) -> dict:
    return _verdict(verify_run(c.ed_run, trust_store=c.store, task_dir=c.task), c.work)


def clean_loop_run(c: Corpus) -> dict:
    return _verdict(verify_run(c.loop_run, key=c.hmac_key, task_dir=c.task), c.work)


def clean_spec_reformatted(c: Corpus) -> dict:
    task = c.copy_task("clean-spec-reformatted")
    (task / "spec.json").write_text(json.dumps(SPEC, indent=4, sort_keys=True) + "\n",
                                    encoding="utf-8")
    return _verdict(verify_run(c.hmac_run, key=c.hmac_key, task_dir=task), c.work)


def clean_unsigned_chain_only(c: Corpus) -> dict:
    return _verdict(verify_run(c.unsigned_run, task_dir=c.task), c.work)


# --- events -----------------------------------------------------------------


def _edit_event(c: Corpus, name: str, mutate) -> dict:
    run = c.copy_run(c.hmac_run, name)
    events = _read_events(run)
    mutate(events)
    _write_events(run, events)
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def event_score_edited(c: Corpus) -> dict:
    def mutate(events):
        for event in events:
            if event["type"] == "sealed_evaluation":
                event["payload"]["score"] = 999.0
    return _edit_event(c, "event-score-edited", mutate)


def event_type_edited(c: Corpus) -> dict:
    def mutate(events):
        for event in events:
            if event["type"] == "sealed_evaluation":
                event["type"] = "sealed_evaluatioX"
    return _edit_event(c, "event-type-edited", mutate)


def event_budget_edited(c: Corpus) -> dict:
    def mutate(events):
        for event in events:
            if event["type"] == "budget":
                event["payload"]["wallclock_s"] = 0.0
    return _edit_event(c, "event-budget-edited", mutate)


def event_deleted(c: Corpus) -> dict:
    def mutate(events):
        del events[1]
    return _edit_event(c, "event-deleted", mutate)


def event_reordered(c: Corpus) -> dict:
    def mutate(events):
        events[1], events[2] = events[2], events[1]
    return _edit_event(c, "event-reordered", mutate)


def event_appended(c: Corpus) -> dict:
    run = c.copy_run(c.hmac_run, "event-appended")
    events = _read_events(run)
    forged = {"seq": len(events), "ts": "2026-12-25T00:00:00+00:00",
              "type": "sealed_evaluation",
              "payload": {"program": "program_0", "score": 999.0, "exit_code": 0,
                          "sealed": True},
              "prev_hash": events[-1]["hash"]}
    forged["hash"] = sha256_bytes(canonical_json(forged))
    events.append(forged)
    _write_events(run, events)
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def event_truncated(c: Corpus) -> dict:
    run = c.copy_run(c.hmac_run, "event-truncated")
    events = _read_events(run)
    _write_events(run, events[:-1])
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def event_duplicated(c: Corpus) -> dict:
    run = c.copy_run(c.hmac_run, "event-duplicated")
    events = _read_events(run)
    events.insert(2, copy.deepcopy(events[1]))
    _write_events(run, events)
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def event_invalid_json(c: Corpus) -> dict:
    run = c.copy_run(c.hmac_run, "event-invalid-json")
    lines = (run / "events.jsonl").read_text(encoding="utf-8").splitlines()
    lines[1] = "{not json"
    (run / "events.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def event_prev_hash_edited(c: Corpus) -> dict:
    def mutate(events):
        events[1]["prev_hash"] = "0" * 64
    return _edit_event(c, "event-prev-hash-edited", mutate)


def event_hash_swapped(c: Corpus) -> dict:
    def mutate(events):
        events[1]["hash"], events[2]["hash"] = events[2]["hash"], events[1]["hash"]
    return _edit_event(c, "event-hash-swapped", mutate)


def events_missing(c: Corpus) -> dict:
    run = c.copy_run(c.hmac_run, "events-missing")
    (run / "events.jsonl").unlink()
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


# --- manifest ---------------------------------------------------------------


def _edit_manifest(c: Corpus, name: str, mutate, src: Path | None = None) -> dict:
    run = c.copy_run(src or c.hmac_run, name)
    manifest = _read_json(run / "manifest.json")
    mutate(manifest)
    _write_json(run / "manifest.json", manifest)
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def manifest_agent_edited(c: Corpus) -> dict:
    return _edit_manifest(c, "manifest-agent-edited",
                          lambda m: m.__setitem__("agent", "attacker"))


def manifest_evaluator_hash_swapped(c: Corpus) -> dict:
    return _edit_manifest(c, "manifest-evaluator-hash-swapped",
                          lambda m: m.__setitem__("evaluator_sha256", "0" * 64))


def manifest_swapped_other_run(c: Corpus) -> dict:
    run = c.copy_run(c.hmac_run, "manifest-swapped-other-run")
    shutil.copyfile(c.other_run / "manifest.json", run / "manifest.json")
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def manifest_missing(c: Corpus) -> dict:
    run = c.copy_run(c.hmac_run, "manifest-missing")
    (run / "manifest.json").unlink()
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def manifest_invalid_json(c: Corpus) -> dict:
    run = c.copy_run(c.hmac_run, "manifest-invalid-json")
    (run / "manifest.json").write_text("{bad", encoding="utf-8")
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def manifest_score_injected(c: Corpus) -> dict:
    return _edit_manifest(c, "manifest-score-injected",
                          lambda m: m.__setitem__("score", 999.0))


# --- receipt / signature / replay ------------------------------------------


def _edit_receipt(c: Corpus, name: str, mutate, src: Path | None = None,
                  verify_kwargs: dict | None = None) -> dict:
    run = c.copy_run(src or c.hmac_run, name)
    receipt = _read_json(run / "receipt.json")
    mutate(receipt)
    _write_json(run / "receipt.json", receipt)
    kwargs = verify_kwargs if verify_kwargs is not None else {"key": c.hmac_key}
    return _verdict(verify_run(run, task_dir=c.task, **kwargs), c.work)


def receipt_head_swapped(c: Corpus) -> dict:
    other = _read_json(c.other_run / "receipt.json")["head_hash"]
    return _edit_receipt(c, "receipt-head-swapped",
                         lambda r: r.__setitem__("head_hash", other))


def receipt_signature_bitflip(c: Corpus) -> dict:
    return _edit_receipt(c, "receipt-signature-bitflip",
                         lambda r: r.__setitem__("signature", _flip_hex(r["signature"])))


def receipt_ed25519_signature_bitflip(c: Corpus) -> dict:
    return _edit_receipt(c, "receipt-ed25519-signature-bitflip",
                         lambda r: r.__setitem__("signature", _flip_hex(r["signature"])),
                         src=c.ed_run, verify_kwargs={"public_key": c.ed_pub})


def receipt_signature_removed(c: Corpus) -> dict:
    return _edit_receipt(c, "receipt-signature-removed",
                         lambda r: r.pop("signature", None))


def receipt_scheme_downgraded(c: Corpus) -> dict:
    return _edit_receipt(c, "receipt-scheme-downgraded",
                         lambda r: r.__setitem__("scheme", "hmac-sha256-dev"),
                         src=c.ed_run, verify_kwargs={"public_key": c.ed_pub})


def receipt_swapped_other_run(c: Corpus) -> dict:
    run = c.copy_run(c.hmac_run, "receipt-swapped-other-run")
    shutil.copyfile(c.other_run / "receipt.json", run / "receipt.json")
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def receipt_replayed_into_other_run(c: Corpus) -> dict:
    run = c.copy_run(c.other_run, "receipt-replayed-into-other-run")
    shutil.copyfile(c.hmac_run / "receipt.json", run / "receipt.json")
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def receipt_missing(c: Corpus) -> dict:
    run = c.copy_run(c.hmac_run, "receipt-missing")
    (run / "receipt.json").unlink()
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def receipt_invalid_json(c: Corpus) -> dict:
    run = c.copy_run(c.hmac_run, "receipt-invalid-json")
    (run / "receipt.json").write_text("{bad", encoding="utf-8")
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def receipt_last_seq_edited(c: Corpus) -> dict:
    return _edit_receipt(c, "receipt-last-seq-edited",
                         lambda r: r.__setitem__("last_seq", r["last_seq"] + 1))


def receipt_issued_at_edited(c: Corpus) -> dict:
    return _edit_receipt(c, "receipt-issued-at-edited",
                         lambda r: r.__setitem__("issued_at", "2000-01-01T00:00:00+00:00"))


def receipt_task_id_edited(c: Corpus) -> dict:
    return _edit_receipt(c, "receipt-task-id-edited",
                         lambda r: r.__setitem__("task_id", "other-task"))


def receipt_unsigned_downgrade(c: Corpus) -> dict:
    def mutate(receipt):
        receipt["scheme"] = "unsigned-dev"
        receipt["signature"] = None
    return _edit_receipt(c, "receipt-unsigned-downgrade", mutate)


def receipt_wrong_hmac_key(c: Corpus) -> dict:
    return _verdict(verify_run(c.hmac_run, key=b"wrong-hmac-key", task_dir=c.task), c.work)


def receipt_wrong_ed25519_key(c: Corpus) -> dict:
    return _verdict(verify_run(c.ed_run, public_key=c.other_pub, task_dir=c.task), c.work)


def receipt_ed25519_verified_with_hmac_key(c: Corpus) -> dict:
    return _verdict(verify_run(c.ed_run, key=c.hmac_key, task_dir=c.task), c.work)


def receipt_hmac_verified_with_pubkey(c: Corpus) -> dict:
    return _verdict(verify_run(c.hmac_run, public_key=c.ed_pub, task_dir=c.task), c.work)


def receipt_revoked_key(c: Corpus) -> dict:
    return _verdict(verify_run(c.ed_run, trust_store=c.revoked_store, task_dir=c.task), c.work)


def receipt_unknown_key_id(c: Corpus) -> dict:
    return _verdict(verify_run(c.ed_run, trust_store=c.store, key_id="missing-key",
                               task_dir=c.task), c.work)


# --- evidence ---------------------------------------------------------------


def evidence_modified(c: Corpus) -> dict:
    run = c.copy_run(c.hmac_run, "evidence-modified")
    (run / "evidence" / "evidence.json").write_text('{"a": 999, "b": 2, "c": 3}\n',
                                                    encoding="utf-8")
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def evidence_swapped(c: Corpus) -> dict:
    run = c.copy_run(c.loop_run, "evidence-swapped")
    src = (run / "evidence" / "posthoc.json").read_bytes()
    (run / "evidence" / "solver-result.json").write_bytes(src)
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def evidence_deleted(c: Corpus) -> dict:
    run = c.copy_run(c.loop_run, "evidence-deleted")
    (run / "evidence" / "solver-result.json").unlink()
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def evidence_truncated(c: Corpus) -> dict:
    run = c.copy_run(c.loop_run, "evidence-truncated")
    path = run / "evidence" / "evidence.json"
    path.write_bytes(path.read_bytes()[:-3])
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def evidence_reordered(c: Corpus) -> dict:
    run = c.copy_run(c.hmac_run, "evidence-reordered")
    path = run / "evidence" / "evidence.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    reordered = {key: data[key] for key in reversed(list(data))}
    path.write_text(json.dumps(reordered) + "\n", encoding="utf-8")
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def evidence_path_traversal(c: Corpus) -> dict:
    run = c.work / "cases" / "evidence-path-traversal" / "run"
    if run.exists():
        shutil.rmtree(run)
    env = RunEnvelope(run, load_task(c.task), agent="attacker", model="x")
    outside = c.work / "cases" / "evidence-path-traversal" / "escape.txt"
    outside.write_text("outside\n", encoding="utf-8")
    env.record("evidence_attached", {"file": "../escape.txt",
                                     "sha256": sha256_bytes(outside.read_bytes()),
                                     "bytes": outside.stat().st_size})
    env.write_receipt(key=c.hmac_key)
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def evidence_legacy_no_digest(c: Corpus) -> dict:
    run = c.work / "cases" / "evidence-legacy-no-digest" / "run"
    if run.exists():
        shutil.rmtree(run)
    env = RunEnvelope(run, load_task(c.task), agent="legacy", model="x")
    (run / "evidence" / "evidence.json").write_text(EVIDENCE, encoding="utf-8")
    env.record("evidence_attached", {"file": "evidence/evidence.json"})
    env.write_receipt(key=c.hmac_key)
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def evidence_malformed_digest(c: Corpus) -> dict:
    run = c.work / "cases" / "evidence-malformed-digest" / "run"
    if run.exists():
        shutil.rmtree(run)
    env = RunEnvelope(run, load_task(c.task), agent="attacker", model="x")
    (run / "evidence" / "evidence.json").write_text(EVIDENCE, encoding="utf-8")
    env.record("evidence_attached", {"file": "evidence/evidence.json",
                                     "sha256": "abc", "bytes": 1})
    env.write_receipt(key=c.hmac_key)
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


# --- evaluator seal / re-hash ----------------------------------------------


def seal_evaluator_modified(c: Corpus) -> dict:
    task = c.copy_task("seal-evaluator-modified")
    (task / "evaluate.py").write_text(EVALUATOR + "\n# tamper\n", encoding="utf-8")
    return _verdict(verify_run(c.hmac_run, key=c.hmac_key, task_dir=task), c.work)


def seal_evaluator_deleted(c: Corpus) -> dict:
    task = c.copy_task("seal-evaluator-deleted")
    (task / "evaluate.py").unlink()
    return _verdict(verify_run(c.hmac_run, key=c.hmac_key, task_dir=task), c.work)


def seal_task_modified(c: Corpus) -> dict:
    task = c.copy_task("seal-task-modified")
    (task / "task.md").write_text("# mini task tampered\n", encoding="utf-8")
    return _verdict(verify_run(c.hmac_run, key=c.hmac_key, task_dir=task), c.work)


def seal_spec_modified(c: Corpus) -> dict:
    task = c.copy_task("seal-spec-modified")
    _write_json(task / "spec.json", dict(SPEC, metric="other"))
    return _verdict(verify_run(c.hmac_run, key=c.hmac_key, task_dir=task), c.work)


def seal_embedded_evaluator_modified(c: Corpus) -> dict:
    run = c.copy_run(c.hmac_run, "seal-embedded-evaluator-modified")
    path = run / "sealed" / "evaluate.py"
    path.write_text(path.read_text(encoding="utf-8") + "\n# tamper\n", encoding="utf-8")
    return _verdict(verify_run(run, key=c.hmac_key), c.work)


def seal_embedded_evaluator_deleted(c: Corpus) -> dict:
    run = c.copy_run(c.hmac_run, "seal-embedded-evaluator-deleted")
    (run / "sealed" / "evaluate.py").unlink()
    return _verdict(verify_run(run, key=c.hmac_key), c.work)


def seal_manifest_missing_pin(c: Corpus) -> dict:
    from types import SimpleNamespace

    run = c.work / "cases" / "seal-manifest-missing-pin" / "run"
    if run.exists():
        shutil.rmtree(run)
    stub = SimpleNamespace(
        spec=SimpleNamespace(task_id="mini", version="0.1.0"),
        hashes=lambda: {"task_sha256": "a" * 64, "spec_sha256": "b" * 64},
    )
    env = RunEnvelope(run, stub, agent="attacker", model="x")
    env.record("sealed_evaluation", {"program": "program_0", "score": 1.0,
                                     "exit_code": 0, "sealed": True})
    env.write_receipt(key=c.hmac_key)
    return _verdict(verify_run(run, key=c.hmac_key, task_dir=c.task), c.work)


def seal_legacy_run_unchecked(c: Corpus) -> dict:
    return _verdict(verify_run(c.legacy_run, key=c.hmac_key), c.work)


# --- canonical + legacy receipts -------------------------------------------


def canonical_ok(c: Corpus) -> dict:
    return _receipt_verdict(verify_receipt(c.canonical, trust_store=c.store))


def canonical_tampered_payload(c: Corpus) -> dict:
    receipt = copy.deepcopy(c.canonical)
    receipt["payload"]["score"] = 999.0
    return _receipt_verdict(verify_receipt(receipt, trust_store=c.store))


def canonical_tampered_signature(c: Corpus) -> dict:
    receipt = copy.deepcopy(c.canonical)
    receipt["signature"] = _flip_hex(receipt["signature"])
    return _receipt_verdict(verify_receipt(receipt, trust_store=c.store))


def canonical_wrong_key(c: Corpus) -> dict:
    receipt = sign_receipt({"run_id": "corpus-run-1", "score": 1.0, "task_id": "mini"},
                           c.other_priv, key_id=c.key_id, kind="run-record",
                           nonce="00112233445566778899aabbccddeeff",
                           issued_at="2026-12-25T00:00:00Z")
    return _receipt_verdict(verify_receipt(receipt, trust_store=c.store))


def canonical_unknown_key_id(c: Corpus) -> dict:
    receipt = sign_receipt({"run_id": "corpus-run-1"}, c.ed_priv,
                           key_id="missing-key", kind="run-record",
                           nonce="00112233445566778899aabbccddeeff",
                           issued_at="2026-12-25T00:00:00Z")
    return _receipt_verdict(verify_receipt(receipt, trust_store=c.store))


def canonical_revoked_key(c: Corpus) -> dict:
    return _receipt_verdict(verify_receipt(c.canonical, trust_store=c.revoked_store))


def canonical_embedded_public_key(c: Corpus) -> dict:
    receipt = copy.deepcopy(c.canonical)
    receipt["public_key"] = base64.b64encode(
        c.ed_pub.public_bytes_raw()).decode("ascii")
    return _receipt_verdict(verify_receipt(receipt, trust_store=c.store))


def canonical_replayed(c: Corpus) -> dict:
    guard = ReplayGuard()
    first = verify_receipt(c.canonical, trust_store=c.store, replay_guard=guard)
    second = verify_receipt(c.canonical, trust_store=c.store, replay_guard=guard)
    return {"first_ok": first.ok, "ok": second.ok, "reason": second.reason,
            "format": second.format, "trust": second.trust}


def canonical_expected_mismatch(c: Corpus) -> dict:
    return _receipt_verdict(verify_receipt(c.canonical, trust_store=c.store,
                                           expected={"run_id": "other-run"}))


def canonical_ingest_hmac_rejected(c: Corpus) -> dict:
    return _receipt_verdict(verify_for_ingest(c.vectors["receipts"]["core_hmac_ok"],
                                              c.vector_store))


def canonical_ingest_unsigned_rejected(c: Corpus) -> dict:
    return _receipt_verdict(verify_for_ingest(c.vectors["receipts"]["core_unsigned"],
                                              c.vector_store))


def canonical_ingest_no_trust_store(c: Corpus) -> dict:
    return _receipt_verdict(verify_for_ingest(c.canonical, None))


def legacy_labs_ok(c: Corpus) -> dict:
    return _receipt_verdict(verify_receipt(c.vectors["receipts"]["labs_ok"],
                                           trust_store=c.vector_store))


def legacy_labs_tampered(c: Corpus) -> dict:
    receipt = copy.deepcopy(c.vectors["receipts"]["labs_ok"])
    receipt["payload"]["payload_sha256"] = "0" * 64
    return _receipt_verdict(verify_receipt(receipt, trust_store=c.vector_store))


def legacy_contextdesk_ok(c: Corpus) -> dict:
    return _receipt_verdict(verify_receipt(c.vectors["receipts"]["contextdesk_ok"],
                                           trust_store=c.vector_store))


def legacy_contextdesk_tampered(c: Corpus) -> dict:
    receipt = copy.deepcopy(c.vectors["receipts"]["contextdesk_ok"])
    receipt["payload"]["evidence_map_sha256"] = "0" * 64
    return _receipt_verdict(verify_receipt(receipt, trust_store=c.vector_store))


def legacy_core_ed25519_ok(c: Corpus) -> dict:
    return _receipt_verdict(verify_receipt(c.vectors["receipts"]["core_ed25519_ok"],
                                           trust_store=c.vector_store))


def legacy_core_ed25519_tampered(c: Corpus) -> dict:
    receipt = copy.deepcopy(c.vectors["receipts"]["core_ed25519_ok"])
    receipt["head_hash"] = "0" * 64
    return _receipt_verdict(verify_receipt(receipt, trust_store=c.vector_store))


def legacy_core_hmac_ok(c: Corpus) -> dict:
    return _receipt_verdict(verify_receipt(c.vectors["receipts"]["core_hmac_ok"],
                                           hmac_key=c.vector_hmac_key))


def legacy_core_hmac_wrong_key(c: Corpus) -> dict:
    return _receipt_verdict(verify_receipt(c.vectors["receipts"]["core_hmac_ok"],
                                           hmac_key=b"wrong-key"))


def legacy_core_unsigned(c: Corpus) -> dict:
    return _receipt_verdict(verify_receipt(c.vectors["receipts"]["core_unsigned"]))


def legacy_embedded_key_untrusted(c: Corpus) -> dict:
    return _receipt_verdict(verify_for_ingest(
        c.vectors["receipts"]["labs_attacker_embedded_key"], c.vector_store))


def legacy_revoked_key(c: Corpus) -> dict:
    return _receipt_verdict(verify_for_ingest(
        c.vectors["receipts"]["canonical_revoked_key"], c.vector_store))


# --- CLI exit codes ---------------------------------------------------------


def cli_verify_clean_hmac(c: Corpus) -> dict:
    return _cli_verdict(["verify", str(c.hmac_run), "--key-file", str(c.hmac_key_file),
                         "--task-dir", str(c.task)], c.work)


def cli_verify_clean_ed25519(c: Corpus) -> dict:
    return _cli_verdict(["verify", str(c.ed_run), "--pub-key-file", str(c.ed_pub_file),
                         "--task-dir", str(c.task)], c.work)


def cli_verify_tampered(c: Corpus) -> dict:
    run = c.copy_run(c.hmac_run, "cli-verify-tampered")
    events = _read_events(run)
    for event in events:
        if event["type"] == "sealed_evaluation":
            event["payload"]["score"] = 999.0
    _write_events(run, events)
    return _cli_verdict(["verify", str(run), "--key-file", str(c.hmac_key_file),
                         "--task-dir", str(c.task)], c.work)


def cli_verify_unsigned(c: Corpus) -> dict:
    return _cli_verdict(["verify", str(c.unsigned_run), "--task-dir", str(c.task)], c.work)


def cli_verify_unsigned_allow(c: Corpus) -> dict:
    return _cli_verdict(["verify", str(c.unsigned_run), "--task-dir", str(c.task),
                         "--allow-untrusted"], c.work)


def cli_verify_wrong_pubkey(c: Corpus) -> dict:
    return _cli_verdict(["verify", str(c.ed_run), "--pub-key-file", str(c.other_pub_file)],
                        c.work)


def cli_verify_seal_failed(c: Corpus) -> dict:
    task = c.copy_task("cli-verify-seal-failed")
    (task / "evaluate.py").write_text(EVALUATOR + "\n# tamper\n", encoding="utf-8")
    return _cli_verdict(["verify", str(c.hmac_run), "--key-file", str(c.hmac_key_file),
                         "--task-dir", str(task)], c.work)


def cli_verify_embedded_evaluator_tampered(c: Corpus) -> dict:
    run = c.copy_run(c.ed_run, "cli-verify-embedded-evaluator-tampered")
    path = run / "sealed" / "evaluate.py"
    path.write_text(path.read_text(encoding="utf-8") + "\n# tamper\n", encoding="utf-8")
    return _cli_verdict(["verify", str(run), "--pub-key-file", str(c.ed_pub_file)], c.work)


def cli_verify_trust_store(c: Corpus) -> dict:
    return _cli_verdict(["verify", str(c.ed_run), "--trust-store", str(c.store_path)],
                        c.work)


def cli_verify_revoked_store(c: Corpus) -> dict:
    return _cli_verdict(["verify", str(c.ed_run), "--trust-store",
                         str(c.revoked_store_path)], c.work)


MUTATIONS = {
    "clean-hmac-run": clean_hmac_run,
    "clean-ed25519-run": clean_ed25519_run,
    "clean-ed25519-trust-store": clean_ed25519_trust_store,
    "clean-loop-run": clean_loop_run,
    "clean-spec-reformatted": clean_spec_reformatted,
    "clean-unsigned-chain-only": clean_unsigned_chain_only,
    "event-score-edited": event_score_edited,
    "event-type-edited": event_type_edited,
    "event-budget-edited": event_budget_edited,
    "event-deleted": event_deleted,
    "event-reordered": event_reordered,
    "event-appended": event_appended,
    "event-truncated": event_truncated,
    "event-duplicated": event_duplicated,
    "event-invalid-json": event_invalid_json,
    "event-prev-hash-edited": event_prev_hash_edited,
    "event-hash-swapped": event_hash_swapped,
    "events-missing": events_missing,
    "manifest-agent-edited": manifest_agent_edited,
    "manifest-evaluator-hash-swapped": manifest_evaluator_hash_swapped,
    "manifest-swapped-other-run": manifest_swapped_other_run,
    "manifest-missing": manifest_missing,
    "manifest-invalid-json": manifest_invalid_json,
    "manifest-score-injected": manifest_score_injected,
    "receipt-head-swapped": receipt_head_swapped,
    "receipt-signature-bitflip": receipt_signature_bitflip,
    "receipt-ed25519-signature-bitflip": receipt_ed25519_signature_bitflip,
    "receipt-signature-removed": receipt_signature_removed,
    "receipt-scheme-downgraded": receipt_scheme_downgraded,
    "receipt-swapped-other-run": receipt_swapped_other_run,
    "receipt-replayed-into-other-run": receipt_replayed_into_other_run,
    "receipt-missing": receipt_missing,
    "receipt-invalid-json": receipt_invalid_json,
    "receipt-last-seq-edited": receipt_last_seq_edited,
    "receipt-issued-at-edited": receipt_issued_at_edited,
    "receipt-task-id-edited": receipt_task_id_edited,
    "receipt-unsigned-downgrade": receipt_unsigned_downgrade,
    "receipt-wrong-hmac-key": receipt_wrong_hmac_key,
    "receipt-wrong-ed25519-key": receipt_wrong_ed25519_key,
    "receipt-ed25519-verified-with-hmac-key": receipt_ed25519_verified_with_hmac_key,
    "receipt-hmac-verified-with-pubkey": receipt_hmac_verified_with_pubkey,
    "receipt-revoked-key": receipt_revoked_key,
    "receipt-unknown-key-id": receipt_unknown_key_id,
    "evidence-modified": evidence_modified,
    "evidence-swapped": evidence_swapped,
    "evidence-deleted": evidence_deleted,
    "evidence-truncated": evidence_truncated,
    "evidence-reordered": evidence_reordered,
    "evidence-path-traversal": evidence_path_traversal,
    "evidence-legacy-no-digest": evidence_legacy_no_digest,
    "evidence-malformed-digest": evidence_malformed_digest,
    "seal-evaluator-modified": seal_evaluator_modified,
    "seal-evaluator-deleted": seal_evaluator_deleted,
    "seal-task-modified": seal_task_modified,
    "seal-spec-modified": seal_spec_modified,
    "seal-embedded-evaluator-modified": seal_embedded_evaluator_modified,
    "seal-embedded-evaluator-deleted": seal_embedded_evaluator_deleted,
    "seal-manifest-missing-pin": seal_manifest_missing_pin,
    "seal-legacy-run-unchecked": seal_legacy_run_unchecked,
    "canonical-ok": canonical_ok,
    "canonical-tampered-payload": canonical_tampered_payload,
    "canonical-tampered-signature": canonical_tampered_signature,
    "canonical-wrong-key": canonical_wrong_key,
    "canonical-unknown-key-id": canonical_unknown_key_id,
    "canonical-revoked-key": canonical_revoked_key,
    "canonical-embedded-public-key": canonical_embedded_public_key,
    "canonical-replayed": canonical_replayed,
    "canonical-expected-mismatch": canonical_expected_mismatch,
    "canonical-ingest-hmac-rejected": canonical_ingest_hmac_rejected,
    "canonical-ingest-unsigned-rejected": canonical_ingest_unsigned_rejected,
    "canonical-ingest-no-trust-store": canonical_ingest_no_trust_store,
    "legacy-labs-ok": legacy_labs_ok,
    "legacy-labs-tampered": legacy_labs_tampered,
    "legacy-contextdesk-ok": legacy_contextdesk_ok,
    "legacy-contextdesk-tampered": legacy_contextdesk_tampered,
    "legacy-core-ed25519-ok": legacy_core_ed25519_ok,
    "legacy-core-ed25519-tampered": legacy_core_ed25519_tampered,
    "legacy-core-hmac-ok": legacy_core_hmac_ok,
    "legacy-core-hmac-wrong-key": legacy_core_hmac_wrong_key,
    "legacy-core-unsigned": legacy_core_unsigned,
    "legacy-embedded-key-untrusted": legacy_embedded_key_untrusted,
    "legacy-revoked-key": legacy_revoked_key,
    "cli-verify-clean-hmac": cli_verify_clean_hmac,
    "cli-verify-clean-ed25519": cli_verify_clean_ed25519,
    "cli-verify-tampered": cli_verify_tampered,
    "cli-verify-unsigned": cli_verify_unsigned,
    "cli-verify-unsigned-allow": cli_verify_unsigned_allow,
    "cli-verify-wrong-pubkey": cli_verify_wrong_pubkey,
    "cli-verify-seal-failed": cli_verify_seal_failed,
    "cli-verify-embedded-evaluator-tampered": cli_verify_embedded_evaluator_tampered,
    "cli-verify-trust-store": cli_verify_trust_store,
    "cli-verify-revoked-store": cli_verify_revoked_store,
}


def _matches(expected: dict, actual: dict) -> bool:
    for key, want in expected.items():
        if key == "errors_include":
            text = " | ".join(actual.get("errors", []))
            if not all(part in text for part in want):
                return False
        elif key == "stdout_include":
            text = actual.get("stdout", "")
            if not all(part in text for part in want):
                return False
        elif actual.get(key) != want:
            return False
    return True


def load_cases(path: Path | None = None) -> list[dict]:
    path = path or Path(__file__).resolve().parent / "cases.json"
    return json.loads(path.read_text(encoding="utf-8"))["cases"]


def run_corpus(work_dir: Path | None = None, cases_path: Path | None = None) -> dict:
    cases = load_cases(cases_path)
    case_ids = [case["id"] for case in cases]
    if len(set(case_ids)) != len(case_ids):
        raise ValueError("duplicate case id in corpus")
    missing = sorted(set(case_ids) - set(MUTATIONS))
    extra = sorted(set(MUTATIONS) - set(case_ids))
    if missing or extra:
        raise ValueError(f"corpus/cases.json mismatch: missing={missing} extra={extra}")

    temp = None
    if work_dir is None:
        temp = tempfile.mkdtemp(prefix="dirgha-tamper-corpus-")
        work_dir = Path(temp)
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    try:
        corpus = Corpus(work_dir)
        results = []
        for case in cases:
            actual = MUTATIONS[case["id"]](corpus)
            matched = _matches(case["expected"], actual)
            results.append({
                "id": case["id"],
                "category": case["category"],
                "description": case["description"],
                "expected": case["expected"],
                "actual": actual,
                "matched": matched,
            })
    finally:
        if temp is not None:
            shutil.rmtree(temp, ignore_errors=True)

    by_category: dict[str, dict] = {}
    for item in results:
        bucket = by_category.setdefault(item["category"], {"total": 0, "matched": 0})
        bucket["total"] += 1
        bucket["matched"] += int(item["matched"])
    matched_count = sum(1 for item in results if item["matched"])
    return {
        "schema": RESULTS_SCHEMA,
        "corpus_schema": CORPUS_SCHEMA,
        "summary": {
            "total": len(results),
            "matched": matched_count,
            "mismatched": len(results) - matched_count,
            "passed": matched_count == len(results),
            "by_category": by_category,
        },
        "cases": results,
    }


def render_markdown(report: dict) -> str:
    summary = report["summary"]
    lines = [
        "# Tamper corpus results",
        "",
        f"- cases: **{summary['total']}**",
        f"- matched expected verdict: **{summary['matched']}**",
        f"- mismatched: **{summary['mismatched']}**",
        f"- passed: **{str(summary['passed']).lower()}**",
        "",
        "| category | matched | total |",
        "|---|---:|---:|",
    ]
    for category, bucket in summary["by_category"].items():
        lines.append(f"| {category} | {bucket['matched']} | {bucket['total']} |")
    lines += ["", "| case | category | expected | actual | verdict |",
              "|---|---|---|---|---|"]
    for item in report["cases"]:
        expected = item["expected"]
        actual = item["actual"]
        exp_bits = []
        for key in ("ok", "trust", "seal", "evidence", "reason", "format", "exit_code"):
            if key in expected:
                exp_bits.append(f"{key}={expected[key]}")
        if "errors_include" in expected:
            exp_bits.append("errors~" + ",".join(expected["errors_include"]))
        if "stdout_include" in expected:
            exp_bits.append("stdout~" + ",".join(expected["stdout_include"]))
        act_bits = []
        for key in ("ok", "trust", "seal", "evidence", "reason", "format", "exit_code"):
            if key in actual:
                act_bits.append(f"{key}={actual[key]}")
        if actual.get("errors"):
            act_bits.append("errors=" + "; ".join(actual["errors"]))
        verdict = "match" if item["matched"] else "MISMATCH"
        lines.append(f"| `{item['id']}` | {item['category']} | {' '.join(exp_bits)} | "
                     f"{' '.join(act_bits)} | {verdict} |")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Dirgha Science tamper corpus")
    parser.add_argument("--out-dir", default=str(Path(__file__).resolve().parent))
    parser.add_argument("--write", action="store_true",
                        help="write results.json and results.md into --out-dir")
    parser.add_argument("--json", action="store_true", help="print the full JSON report")
    args = parser.parse_args(argv)
    report = run_corpus()
    out_dir = Path(args.out_dir)
    if args.write:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "results.json").write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        (out_dir / "results.md").write_text(render_markdown(report), encoding="utf-8")
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        summary = report["summary"]
        print(json.dumps({"total": summary["total"], "matched": summary["matched"],
                          "mismatched": summary["mismatched"],
                          "passed": summary["passed"]}, indent=2))
        for item in report["cases"]:
            if not item["matched"]:
                print(f"MISMATCH {item['id']}: expected={item['expected']} "
                      f"actual={item['actual']}", file=sys.stderr)
    return 0 if report["summary"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
