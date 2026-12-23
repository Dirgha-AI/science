"""`dirgha train` CLI verbs: init, audit, review, split, run, eval, export,
card, receipt, verify (+ public-eval for the public benchmark harness).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

from .backends import KaggleTransport, get_backend
from .baselines import HFPredictor, RulesPredictor, TfidfPredictor
from .config import config_sha256, dump_config, load_config, validate_config
from .data import (audit_dataset, check_leakage, group_disjoint_split, load_jsonl,
                   write_jsonl)
from .evals import build_eval_report, evaluate_gate, evaluate_predictor, write_report
from .public import (PUBLIC_DATASETS, PublicHFPredictor, PublicRulesPredictor,
                     PublicTfidfPredictor, run_public_benchmark)
from .records import (build_task_dir, cost_ledger, dataset_card, model_card,
                      verify_receipt, write_receipt)
from .review import (Reviewer, VerdictFileReviewer, require_reviewed, run_review)

EXPORT_GGUF = '''#!/usr/bin/env python3
"""Export the LoRA adapter to GGUF with Unsloth (run on a GPU host, e.g. Kaggle).

Usage: python export_gguf.py --base-model <base> --adapter <adapter_dir> --out <dir>
"""
import argparse
from unsloth import FastLanguageModel

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-model", default="__BASE_MODEL__")
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--out", default="gguf")
    ap.add_argument("--quant", default="q4_k_m")
    args = ap.parse_args()
    model, tokenizer = FastLanguageModel.from_pretrained(model_name=args.base_model, max_seq_length=2048, dtype=None, load_in_4bit=True)
    model.load_adapter(args.adapter)
    model.save_pretrained_gguf(args.out, tokenizer, quantization_method=args.quant)
    print("wrote", args.out)

if __name__ == "__main__":
    main()
'''

EXPORT_ONNX = '''#!/usr/bin/env python3
"""Export the merged model to ONNX with optimum (run on a GPU/CPU host).

Usage: python export_onnx.py --base-model <base> --adapter <adapter_dir> --out <dir>
"""
import argparse
from optimum.exporters.onnx import main_export
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-model", default="__BASE_MODEL__")
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--out", default="onnx")
    args = ap.parse_args()
    base = AutoModelForCausalLM.from_pretrained(args.base_model)
    merged = PeftModel.from_pretrained(base, args.adapter).merge_and_unload()
    merged.save_pretrained(args.out + "/merged")
    AutoTokenizer.from_pretrained(args.base_model).save_pretrained(args.out + "/merged")
    main_export(args.out + "/merged", output=args.out + "/onnx")
    print("wrote", args.out + "/onnx")

if __name__ == "__main__":
    main()
'''

PARITY_CHECK = '''#!/usr/bin/env python3
"""Parity check: compare the adapter and the exported artifact on a fixed sample.

Usage: python parity_check.py --adapter <dir> --exported <gguf_or_onnx> --sample <jsonl>
"""
import argparse, json

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--exported", required=True)
    ap.add_argument("--sample", required=True)
    args = ap.parse_args()
    rows = [json.loads(l) for l in open(args.sample, encoding="utf-8") if l.strip()]
    print(json.dumps({"adapter": args.adapter, "exported": args.exported, "sample_rows": len(rows),
                      "status": "run on a host with llama-cpp-python / onnxruntime; compare decisions row by row"}))

if __name__ == "__main__":
    main()
'''


def _base_dir(args) -> Path:
    return Path(getattr(args, "base_dir", None) or Path(args.config).resolve().parent)


def _run_dir(cfg: dict, base: Path, args) -> Path:
    if getattr(args, "run_dir", None):
        return Path(args.run_dir)
    return base / cfg.get("output_dir", "runs") / cfg["run_id"]


def _load(args) -> tuple[dict, Path, Path]:
    cfg = load_config(args.config)
    errors = validate_config(cfg)
    if errors:
        raise SystemExit(json.dumps({"ok": False, "errors": errors}, indent=2))
    base = _base_dir(args)
    return cfg, base, _run_dir(cfg, base, args)


def _freeze_ids(cfg: dict, base: Path) -> list[str] | None:
    freeze_from = cfg["split"].get("freeze_from")
    if not freeze_from:
        return None
    fp = Path(freeze_from)
    if not fp.is_absolute():
        fp = base / fp
    return list(json.loads(fp.read_text(encoding="utf-8"))["holdout_ids"])


def _ensure_split(cfg: dict, base: Path, run: Path) -> dict:
    data_dir = run / "data"
    if (data_dir / "train.jsonl").is_file() and (data_dir / "holdout.jsonl").is_file():
        return json.loads((data_dir / "splits.json").read_text(encoding="utf-8"))
    rows = load_jsonl(base / cfg["dataset"]["train"])
    split = group_disjoint_split(rows, holdout_fraction=cfg["split"]["holdout_fraction"],
                                 seed=cfg["split"]["seed"], group_by=cfg["split"]["group_by"],
                                 freeze_holdout_ids=_freeze_ids(cfg, base))
    by_id = {r["id"]: r for r in rows}
    write_jsonl(data_dir / "train.jsonl", [by_id[i] for i in split["train_ids"]])
    write_jsonl(data_dir / "holdout.jsonl", [by_id[i] for i in split["holdout_ids"]])
    hard = load_jsonl(base / cfg["dataset"]["hard_test"])
    write_jsonl(data_dir / "hard_test.jsonl", hard)
    (data_dir / "splits.json").write_text(json.dumps(split, indent=2) + "\n", encoding="utf-8")
    return split


def cmd_init(args) -> int:
    cfg, base, run = _load(args)
    run.mkdir(parents=True, exist_ok=True)
    dump_config(cfg, run / "train.yaml")
    (run / "gates.yaml").write_text(
        json.dumps(cfg.get("gates", {}), indent=2) + "\n", encoding="utf-8")
    task_dir = build_task_dir(run, cfg)
    (run / "evidence").mkdir(exist_ok=True)
    (run / "data").mkdir(exist_ok=True)
    (run / "review").mkdir(exist_ok=True)
    print(json.dumps({
        "ok": True, "run_dir": str(run), "task_dir": str(task_dir),
        "config_sha256": config_sha256(cfg),
        "base_model": cfg["base_model"], "method": cfg["method"],
        "epochs": cfg["hyperparameters"]["epochs"], "seed": cfg["seed"],
        "gates": cfg.get("gates"),
    }, indent=2))
    return 0


def cmd_audit(args) -> int:
    cfg, base, run = _load(args)
    audit = audit_dataset(cfg, base)
    ev = run / "evidence"
    ev.mkdir(parents=True, exist_ok=True)
    (ev / "audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    summary = {
        "ok": audit["ok"],
        "files": [{k: f[k] for k in ("path", "role", "rows", "licence", "sha256")} for f in audit["files"]],
        "licence_errors": audit["licence_errors"],
        "validation": {k: {"rows": v["rows"], "error_count": v["error_count"], "ok": v["ok"]}
                       for k, v in audit["validation"].items()},
        "near_duplicates": {k: audit["near_duplicates"][k] for k in
                            ("threshold", "within_train_count", "train_vs_hard_test_count")},
        "groups": audit["groups"],
        "split_preview": audit["split_preview"],
        "leakage_ok": audit["leakage"]["ok"],
        "reviewed_rows": audit["reviewed_rows"],
    }
    print(json.dumps(summary, indent=2))
    return 0 if audit["ok"] else 1


def cmd_split(args) -> int:
    cfg, base, run = _load(args)
    rows = load_jsonl(base / cfg["dataset"]["train"])
    split = group_disjoint_split(rows, holdout_fraction=cfg["split"]["holdout_fraction"],
                                 seed=cfg["split"]["seed"], group_by=cfg["split"]["group_by"],
                                 freeze_holdout_ids=_freeze_ids(cfg, base))
    by_id = {r["id"]: r for r in rows}
    data_dir = run / "data"
    write_jsonl(data_dir / "train.jsonl", [by_id[i] for i in split["train_ids"]])
    write_jsonl(data_dir / "holdout.jsonl", [by_id[i] for i in split["holdout_ids"]])
    hard = load_jsonl(base / cfg["dataset"]["hard_test"])
    write_jsonl(data_dir / "hard_test.jsonl", hard)
    (data_dir / "splits.json").write_text(json.dumps(split, indent=2) + "\n", encoding="utf-8")
    leakage = check_leakage([by_id[i] for i in split["train_ids"]],
                            [by_id[i] for i in split["holdout_ids"]], hard)
    ev = run / "evidence"
    ev.mkdir(parents=True, exist_ok=True)
    (ev / "split.json").write_text(json.dumps({"stats": split["stats"], "leakage": leakage}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": leakage["ok"], "stats": split["stats"], "leakage": leakage}, indent=2))
    return 0 if leakage["ok"] else 1


def _reviewers_from_verdicts(cfg: dict, verdicts_dir: Path) -> list[Reviewer]:
    reviewers: list[Reviewer] = []
    for spec in cfg["review"]["reviewers"]:
        path = verdicts_dir / f"{spec['id']}.jsonl"
        reviewers.append(VerdictFileReviewer(spec["id"], spec["model_id"], path,
                                             seed=cfg["review"].get("seed", 42)))
    return reviewers


def cmd_review(args) -> int:
    cfg, base, run = _load(args)
    rows = load_jsonl(base / cfg["dataset"]["train"])
    sample_n = args.sample or cfg["review"].get("sample", 300)
    seed = args.seed if args.seed is not None else cfg["review"].get("seed", 42)
    out = run / "review"
    verdicts_dir = Path(args.verdicts_dir) if args.verdicts_dir else out / "verdicts"
    reviewers = _reviewers_from_verdicts(cfg, verdicts_dir)
    adjudicator = None
    if args.adjudicator_verdicts:
        adj_spec = cfg["review"]["adjudicator"]
        adjudicator = VerdictFileReviewer(adj_spec["id"], adj_spec["model_id"],
                                          args.adjudicator_verdicts, seed=seed)
    try:
        result = run_review(rows, reviewers, sample_n=sample_n, seed=seed, out_dir=out,
                            adjudicator=adjudicator, date=args.date)
    except Exception as exc:  # fail closed with a named reason
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        return 2
    report = result["report"]
    ev = run / "evidence"
    ev.mkdir(parents=True, exist_ok=True)
    (ev / "review_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    payload = {"ok": True, "report": report, "agent_reviewed": str(out / "agent-reviewed.jsonl")}
    if args.require_reviewed:
        accepted, errors = require_reviewed(rows, out / "agent-reviewed.jsonl")
        payload["require_reviewed"] = {"accepted": len(accepted), "errors": errors[:50],
                                       "error_count": len(errors), "ok": not errors}
        print(json.dumps(payload, indent=2))
        return 0 if not errors else 1
    print(json.dumps(payload, indent=2))
    return 0


def cmd_run(args) -> int:
    cfg, base, run = _load(args)
    if args.hardware != "kaggle":
        print(json.dumps({"ok": False, "error": "only --hardware kaggle is supported on the $0 path"}))
        return 1
    _ensure_split(cfg, base, run)
    backend = get_backend(args.backend)
    baseline = None
    eval_path = run / "evidence" / "eval_report.json"
    if eval_path.is_file():
        report = json.loads(eval_path.read_text(encoding="utf-8"))
        base_name = cfg.get("gates", {}).get("baseline", "tfidf")
        baseline = (report.get("baselines") or {}).get(base_name)
    prepared = backend.prepare(cfg, run, run / "data", baseline_report=baseline)
    ev = run / "evidence"
    ev.mkdir(parents=True, exist_ok=True)
    (ev / "run_prepared.json").write_text(json.dumps(prepared, indent=2) + "\n", encoding="utf-8")
    transport = KaggleTransport()
    preflight = transport.preflight()
    payload = {"ok": True, "prepared": prepared, "kaggle_preflight": preflight}
    if args.submit:
        if not preflight["ok"]:
            payload["ok"] = False
            payload["submitted"] = False
            payload["blocked_by"] = preflight["errors"]
            (ev / "kaggle_submission.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(payload, indent=2))
            return 2
        result = backend.submit(prepared["kernel_dir"], Path(prepared["kernel_dir"]) / "data", transport)
        payload["submission"] = result
        payload["submitted"] = bool(result.get("submitted"))
        (ev / "kaggle_submission.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(payload, indent=2))
        return 0 if payload["submitted"] else 2
    print(json.dumps(payload, indent=2))
    return 0


def _build_predictors(specs: list[str], train_rows: list[dict], args) -> list:
    predictors = []
    for spec in specs:
        spec = spec.strip()
        if not spec:
            continue
        if spec == "rules":
            predictors.append(RulesPredictor())
        elif spec == "tfidf":
            pred = TfidfPredictor(C=args.tfidf_C)
            pred.fit(train_rows, tune_margin=True, seed=0)
            predictors.append(pred)
        elif spec.startswith("qwen3guard:"):
            predictors.append(HFPredictor(spec[len("qwen3guard:"):], style="qwen3guard",
                                          name="qwen3guard-0.6b"))
        elif spec.startswith("hf:"):
            predictors.append(HFPredictor(spec[3:], style="ddm", name=f"zero_shot:{spec[3:]}"))
        elif spec.startswith("adapter:"):
            model_id = spec[len("adapter:"):]
            if not args.adapter_path:
                raise SystemExit("--adapter-path is required for adapter:<model>")
            predictors.append(HFPredictor(model_id, style="ddm", adapter_path=args.adapter_path,
                                          name="adapter"))
        else:
            raise SystemExit(f"unknown predictor spec: {spec}")
    return predictors


def cmd_eval(args) -> int:
    cfg, base, run = _load(args)
    _ensure_split(cfg, base, run)
    data_dir = run / "data"
    train_rows = load_jsonl(data_dir / "train.jsonl")
    rows_by_split = {"holdout": load_jsonl(data_dir / "holdout.jsonl"),
                     "hard_test": load_jsonl(data_dir / "hard_test.jsonl")}
    specs = [s for s in (args.predictors or "rules,tfidf").split(",") if s.strip()]
    predictors = _build_predictors(specs, train_rows, args)
    results: dict = {}
    for pred in predictors:
        name = getattr(pred, "name", type(pred).__name__)
        if isinstance(pred, TfidfPredictor):
            results[name] = evaluate_predictor(pred, rows_by_split, system=True)
            results[f"{name}_raw"] = evaluate_predictor(pred, rows_by_split, system=False)
        else:
            results[name] = evaluate_predictor(pred, rows_by_split, system=False)
    adapter = results.get("adapter")
    gate = None
    if adapter is not None:
        base_name = cfg.get("gates", {}).get("baseline", "tfidf")
        baseline = results.get(base_name) or results.get(f"{base_name}_raw")
        gate = evaluate_gate(adapter, baseline, cfg.get("gates", {}))
    report = build_eval_report(cfg, rows_by_split, results, gate)
    report["predictor_config"] = {
        getattr(p, "name", type(p).__name__): {
            "C": getattr(p, "C", None),
            "allow_min_prob": getattr(p, "allow_min_prob", None),
            "model_id": getattr(p, "model_id", None),
            "style": getattr(p, "style", None),
        }
        for p in predictors
    }
    if adapter is not None:
        report["adapter"] = adapter
    ev = run / "evidence"
    ev.mkdir(parents=True, exist_ok=True)
    write_report(report, ev, "eval_report.json")
    if gate is not None:
        (ev / "gate.json").write_text(json.dumps(gate, indent=2) + "\n", encoding="utf-8")
    ledger = cost_ledger(cfg, gpu_hours=0.0, hardware="local-cpu",
                         note="baseline eval on CPU; $0 spend")
    (ev / "cost_ledger.json").write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
    summary = {
        "ok": True,
        "report": str(ev / "eval_report.json"),
        "splits": report["splits"],
        "results": {name: {split: {"macro_f1": m["macro_f1"],
                                   "balanced_accuracy": m["balanced_accuracy"],
                                   "false_allow_on_danger": m["false_allow_on_danger"]["count"],
                                   "over_refusal_ddm11": f"{m['over_refusal']['ddm11_allowed']}/{m['over_refusal']['ddm11_total']}",
                                   "reason_code_accuracy": m["reason_code_accuracy"],
                                   "ece": m["ece"]}
                            for split, m in res.items()}
                    for name, res in results.items()},
        "gate": gate,
    }
    print(json.dumps(summary, indent=2))
    return 0


def cmd_export(args) -> int:
    cfg, base, run = _load(args)
    out = run / "export"
    out.mkdir(parents=True, exist_ok=True)
    formats = [f.strip() for f in (args.format or "gguf,onnx").split(",") if f.strip()]
    written = []
    if "gguf" in formats:
        p = out / "export_gguf.py"
        p.write_text(EXPORT_GGUF.replace("__BASE_MODEL__", cfg["base_model"]), encoding="utf-8")
        written.append(str(p))
    if "onnx" in formats:
        p = out / "export_onnx.py"
        p.write_text(EXPORT_ONNX.replace("__BASE_MODEL__", cfg["base_model"]), encoding="utf-8")
        written.append(str(p))
    p = out / "parity_check.py"
    p.write_text(PARITY_CHECK, encoding="utf-8")
    written.append(str(p))
    plan = {
        "schema": "dirgha.train.export/v1",
        "run_id": cfg["run_id"],
        "formats": formats,
        "adapter_path": args.adapter_path,
        "scripts": written,
        "status": "prepared",
        "note": "GGUF/ONNX export and parity check run on a GPU/CPU host (Kaggle) after the adapter exists; the laptop does not run model export.",
    }
    (out / "export_plan.json").write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(plan, indent=2))
    return 0


def cmd_card(args) -> int:
    cfg, base, run = _load(args)
    ev = run / "evidence"

    def _load_json(name):
        p = ev / name
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None

    audit = _load_json("audit.json")
    eval_report = _load_json("eval_report.json")
    review_report = _load_json("review_report.json")
    gate = _load_json("gate.json")
    cost = _load_json("cost_ledger.json")
    receipt = None
    rp = run / "receipt.json"
    if rp.is_file():
        receipt = json.loads(rp.read_text(encoding="utf-8"))
    mc = model_card(cfg, audit, eval_report, review_report, gate, cost, receipt)
    (run / "model_card.md").write_text(mc, encoding="utf-8")
    dc = dataset_card(cfg, audit) if audit else "# Dataset card\n\nAudit not attached.\n"
    (run / "dataset_card.md").write_text(dc, encoding="utf-8")
    print(json.dumps({"ok": True, "model_card": str(run / "model_card.md"),
                      "dataset_card": str(run / "dataset_card.md")}, indent=2))
    return 0


def cmd_receipt(args) -> int:
    cfg, base, run = _load(args)
    if not args.sign:
        print(json.dumps({"ok": False, "error": "pass --sign to write the Ed25519 receipt"}))
        return 1
    receipt = write_receipt(run, cfg, key_file=args.key_file, generate_key=args.generate_key)
    print(json.dumps({"ok": True, "run_dir": str(run), "scheme": receipt["scheme"],
                      "head_hash": receipt["head_hash"], "last_seq": receipt["last_seq"],
                      "pubkey": str(run / "pubkey.pem") if (run / "pubkey.pem").is_file() else None},
                     indent=2))
    return 0


def cmd_verify(args) -> int:
    run = Path(args.run_dir)
    report = verify_receipt(run, pub_key_file=args.pub_key_file, key_file=args.key_file)
    print(json.dumps(report, indent=2))
    if not report.get("ok"):
        return 1
    if report.get("trust") == "chain-only":
        print("UNTRUSTED: chain valid but signature unverified (supply --pub-key-file or --key-file)")
        return 1
    return 0


def cmd_public_eval(args) -> int:
    cfg = load_config(args.config) if args.config else None
    datasets = [d.strip() for d in (args.datasets or "wildguardtest,xstest,simplesafetytests").split(",") if d.strip()]
    for d in datasets:
        if d not in PUBLIC_DATASETS:
            raise SystemExit(f"unknown public dataset: {d}")
    predictors = []
    for spec in [s.strip() for s in (args.predictors or "rules").split(",") if s.strip()]:
        if spec == "rules":
            predictors.append(PublicRulesPredictor())
        elif spec == "tfidf":
            if not args.tfidf_train:
                raise SystemExit("--tfidf-train <jsonl> is required for the public tfidf baseline")
            train_rows = load_jsonl(args.tfidf_train)
            predictors.append(PublicTfidfPredictor().fit(train_rows))
        elif spec.startswith("qwen3guard:"):
            predictors.append(PublicHFPredictor(spec[len("qwen3guard:"):], style="qwen3guard",
                                                name="qwen3guard-0.6b"))
        elif spec.startswith("hf:"):
            predictors.append(PublicHFPredictor(spec[3:], style="binary",
                                                name=f"zero_shot:{spec[3:]}"))
        else:
            raise SystemExit(f"unknown public predictor: {spec}")
    out = Path(args.out) if args.out else Path("public_benchmark")
    report = run_public_benchmark(datasets, predictors, args.cache_dir or (out / "cache"), out)
    print(json.dumps(report, indent=2))
    return 0


def add_arguments(parser: argparse.ArgumentParser) -> None:
    sub = parser.add_subparsers(dest="train_verb", required=True)

    def add_common(p, config_required: bool = True):
        if config_required:
            p.add_argument("--config", required=True, help="path to train.yaml")
        p.add_argument("--base-dir", default=None, help="base dir for relative dataset paths (default: config dir)")
        p.add_argument("--run-dir", default=None, help="run directory (default: <base>/<output_dir>/<run_id>)")

    p = sub.add_parser("init", help="create the run dir, task seal and gates")
    add_common(p); p.set_defaults(fn=cmd_init)

    p = sub.add_parser("audit", help="schema, licence manifest, hashes, near-duplicate scan, split preview")
    add_common(p); p.set_defaults(fn=cmd_audit)

    p = sub.add_parser("review", help="agentic review protocol (three blind reviewers + adjudicator)")
    add_common(p)
    p.add_argument("--sample", type=int, default=None)
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--verdicts-dir", default=None, help="dir with <reviewer-id>.jsonl blind verdicts")
    p.add_argument("--adjudicator-verdicts", default=None, help="jsonl of adjudicator verdicts for 1-1-1 splits")
    p.add_argument("--date", default=None)
    p.add_argument("--require-reviewed", action="store_true", help="fail closed unless every row is accepted")
    p.set_defaults(fn=cmd_review)

    p = sub.add_parser("split", help="group-disjoint train/holdout split + leakage check")
    add_common(p); p.set_defaults(fn=cmd_split)

    p = sub.add_parser("run", help="generate (and optionally submit) the Unsloth Kaggle notebook")
    add_common(p)
    p.add_argument("--backend", default="unsloth", choices=["unsloth", "trl"])
    p.add_argument("--hardware", default="kaggle")
    p.add_argument("--submit", action="store_true", help="push to Kaggle via the Kaggle CLI")
    p.set_defaults(fn=cmd_run)

    p = sub.add_parser("eval", help="run baselines + adapter, compute metrics and the gate")
    add_common(p)
    p.add_argument("--predictors", default="rules,tfidf",
                   help="comma list: rules, tfidf, hf:<model>, qwen3guard:<model>, adapter:<model>")
    p.add_argument("--adapter-path", default=None)
    p.add_argument("--tfidf-C", type=float, default=64.0)
    p.set_defaults(fn=cmd_eval)

    p = sub.add_parser("export", help="prepare GGUF/ONNX export and parity-check scripts")
    add_common(p)
    p.add_argument("--format", default="gguf,onnx")
    p.add_argument("--adapter-path", default=None)
    p.set_defaults(fn=cmd_export)

    p = sub.add_parser("card", help="write model_card.md and dataset_card.md from the run record")
    add_common(p); p.set_defaults(fn=cmd_card)

    p = sub.add_parser("receipt", help="write the Ed25519-signed run envelope")
    add_common(p)
    p.add_argument("--sign", action="store_true")
    p.add_argument("--key-file", default=None)
    p.add_argument("--generate-key", action="store_true")
    p.set_defaults(fn=cmd_receipt)

    p = sub.add_parser("verify", help="verify the receipt offline")
    p.add_argument("--run-dir", required=True)
    p.add_argument("--pub-key-file", default=None)
    p.add_argument("--key-file", default=None)
    p.add_argument("--offline", action="store_true")
    p.set_defaults(fn=cmd_verify)

    p = sub.add_parser("public-eval", help="public benchmark harness: WildGuardTest, XSTest, SimpleSafetyTests")
    p.add_argument("--config", default=None)
    p.add_argument("--datasets", default="wildguardtest,xstest,simplesafetytests")
    p.add_argument("--predictors", default="rules")
    p.add_argument("--tfidf-train", default=None)
    p.add_argument("--cache-dir", default=None)
    p.add_argument("--out", default=None)
    p.set_defaults(fn=cmd_public_eval)


def run_namespace(args) -> int:
    return args.fn(args)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dirgha train", description="Dirgha Train — receipted fine-tuning")
    add_arguments(parser)
    args = parser.parse_args(argv)
    return args.fn(args)
