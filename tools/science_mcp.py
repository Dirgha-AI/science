"""Minimal MCP (stdio JSON-RPC) server for science-kit — M2 surface.

Tools: science_verify (offline envelope verify), science_inspect (manifest+
receipt summary), science_problems (registry board list).
Run: python tools/science_mcp.py   (newline-delimited JSONRPC on stdin/stdout)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dirgha_science.envelope import verify_run
from dirgha_science.problems import load_registry

TRUST_ROOT_PATH: str | None = None

TOOLS = [
    {"name": "science_verify", "description": "Verify a run envelope offline against the configured Ed25519 trust root.",
     "inputSchema": {"type": "object", "properties": {"run_dir": {"type": "string"},
                                                      "task_dir": {"type": "string"}},
                     "required": ["run_dir"]}},
    {"name": "science_inspect", "description": "Read manifest + receipt summary for a run dir.",
     "inputSchema": {"type": "object", "properties": {"run_dir": {"type": "string"}},
                     "required": ["run_dir"]}},
    {"name": "science_problems", "description": "List registered open problems.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "train_init", "description": "Dirgha Train: create the run dir, sealed task and gates from train.yaml.",
     "inputSchema": {"type": "object", "properties": {"config": {"type": "string"}, "run_dir": {"type": "string"},
                                                      "base_dir": {"type": "string"}}, "required": ["config"]}},
    {"name": "train_audit", "description": "Dirgha Train: schema validation, licence manifest, hashes, near-duplicate scan, split preview.",
     "inputSchema": {"type": "object", "properties": {"config": {"type": "string"}, "run_dir": {"type": "string"},
                                                      "base_dir": {"type": "string"}}, "required": ["config"]}},
    {"name": "train_split", "description": "Dirgha Train: group-disjoint train/holdout split with leakage check.",
     "inputSchema": {"type": "object", "properties": {"config": {"type": "string"}, "run_dir": {"type": "string"},
                                                      "base_dir": {"type": "string"}}, "required": ["config"]}},
    {"name": "train_review", "description": "Dirgha Train: agentic review protocol (three blind reviewers, kappa, majority, adjudicator, fail-closed).",
     "inputSchema": {"type": "object", "properties": {"config": {"type": "string"}, "sample": {"type": "integer"},
                                                      "verdicts_dir": {"type": "string"}, "adjudicator_verdicts": {"type": "string"},
                                                      "require_reviewed": {"type": "boolean"}, "run_dir": {"type": "string"},
                                                      "base_dir": {"type": "string"}}, "required": ["config"]}},
    {"name": "train_run", "description": "Dirgha Train: generate the Unsloth Kaggle notebook (and optionally submit via the Kaggle CLI).",
     "inputSchema": {"type": "object", "properties": {"config": {"type": "string"}, "backend": {"type": "string"},
                                                      "hardware": {"type": "string"}, "submit": {"type": "boolean"},
                                                      "run_dir": {"type": "string"}, "base_dir": {"type": "string"}},
                     "required": ["config"]}},
    {"name": "train_eval", "description": "Dirgha Train: run baselines and adapter on holdout + hard test, compute metrics and the gate.",
     "inputSchema": {"type": "object", "properties": {"config": {"type": "string"}, "predictors": {"type": "string"},
                                                      "adapter_path": {"type": "string"}, "run_dir": {"type": "string"},
                                                      "base_dir": {"type": "string"}}, "required": ["config"]}},
    {"name": "train_export", "description": "Dirgha Train: prepare GGUF/ONNX export and parity-check scripts.",
     "inputSchema": {"type": "object", "properties": {"config": {"type": "string"}, "format": {"type": "string"},
                                                      "adapter_path": {"type": "string"}, "run_dir": {"type": "string"},
                                                      "base_dir": {"type": "string"}}, "required": ["config"]}},
    {"name": "train_card", "description": "Dirgha Train: write model_card.md and dataset_card.md from the run record.",
     "inputSchema": {"type": "object", "properties": {"config": {"type": "string"}, "run_dir": {"type": "string"},
                                                      "base_dir": {"type": "string"}}, "required": ["config"]}},
    {"name": "train_receipt", "description": "Dirgha Train: write the Ed25519-signed run envelope over the run artifacts.",
     "inputSchema": {"type": "object", "properties": {"config": {"type": "string"}, "sign": {"type": "boolean"},
                                                      "key_file": {"type": "string"}, "generate_key": {"type": "boolean"},
                                                      "run_dir": {"type": "string"}, "base_dir": {"type": "string"}},
                     "required": ["config"]}},
    {"name": "train_verify", "description": "Dirgha Train: verify a run receipt offline against an Ed25519 public key.",
     "inputSchema": {"type": "object", "properties": {"run_dir": {"type": "string"}, "pub_key_file": {"type": "string"},
                                                      "key_file": {"type": "string"}}, "required": ["run_dir"]}},
    {"name": "train_public_eval", "description": "Dirgha Train: public benchmark harness on WildGuardTest, XSTest, SimpleSafetyTests.",
     "inputSchema": {"type": "object", "properties": {"datasets": {"type": "string"}, "predictors": {"type": "string"},
                                                      "tfidf_train": {"type": "string"}, "cache_dir": {"type": "string"},
                                                      "out": {"type": "string"}}}},
]


def _run_train_cli(argv: list[str]) -> dict:
    import contextlib
    import io

    from dirgha_science.train import cli as train_cli

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = train_cli.main(argv)
    text = buf.getvalue().strip()
    try:
        payload = json.loads(text)
    except ValueError:
        payload = {"output": text}
    if isinstance(payload, dict):
        payload.setdefault("exit_code", rc)
    return payload


def _train_tool(name: str, a: dict) -> dict:
    verb = name[len("train_"):].replace("_", "-")
    argv: list[str] = [verb]
    if verb == "verify":
        argv += ["--run-dir", a["run_dir"]]
        if a.get("pub_key_file"):
            argv += ["--pub-key-file", a["pub_key_file"]]
        if a.get("key_file"):
            argv += ["--key-file", a["key_file"]]
        return _run_train_cli(argv)
    if verb == "public-eval":
        for key, flag in (("datasets", "--datasets"), ("predictors", "--predictors"),
                          ("tfidf_train", "--tfidf-train"), ("cache_dir", "--cache-dir"), ("out", "--out")):
            if a.get(key):
                argv += [flag, str(a[key])]
        return _run_train_cli(argv)
    argv += ["--config", a["config"]]
    if a.get("base_dir"):
        argv += ["--base-dir", a["base_dir"]]
    if a.get("run_dir"):
        argv += ["--run-dir", a["run_dir"]]
    if verb == "review":
        if a.get("sample") is not None:
            argv += ["--sample", str(a["sample"])]
        if a.get("verdicts_dir"):
            argv += ["--verdicts-dir", a["verdicts_dir"]]
        if a.get("adjudicator_verdicts"):
            argv += ["--adjudicator-verdicts", a["adjudicator_verdicts"]]
        if a.get("require_reviewed"):
            argv.append("--require-reviewed")
    elif verb == "run":
        if a.get("backend"):
            argv += ["--backend", a["backend"]]
        if a.get("hardware"):
            argv += ["--hardware", a["hardware"]]
        if a.get("submit"):
            argv.append("--submit")
    elif verb == "eval":
        if a.get("predictors"):
            argv += ["--predictors", a["predictors"]]
        if a.get("adapter_path"):
            argv += ["--adapter-path", a["adapter_path"]]
    elif verb == "export":
        if a.get("format"):
            argv += ["--format", a["format"]]
        if a.get("adapter_path"):
            argv += ["--adapter-path", a["adapter_path"]]
    elif verb == "receipt":
        if a.get("sign"):
            argv.append("--sign")
        if a.get("key_file"):
            argv += ["--key-file", a["key_file"]]
        if a.get("generate_key"):
            argv.append("--generate-key")
    return _run_train_cli(argv)


def _load_trust_root():
    """Load the configured Ed25519 trust root; never trust a run-dir key."""
    path = TRUST_ROOT_PATH or os.environ.get("SCIENCE_PUBKEY_FILE")
    if not path:
        return None, "trust root pubkey not configured (set SCIENCE_PUBKEY_FILE or --pubkey)"
    try:
        from dirgha_science import signing

        return signing.load_public(Path(path).read_bytes()), None
    except Exception as exc:
        return None, f"trust root pubkey unreadable: {exc}"


def _call(name: str, arguments: dict) -> dict:
    if name == "science_verify":
        pub, err = _load_trust_root()
        if err:
            return {"ok": False, "errors": [err], "head_hash": None,
                    "trust": "chain-only", "seal": "unchecked", "evidence": "unchecked"}
        report = verify_run(arguments["run_dir"], public_key=pub,
                            task_dir=arguments.get("task_dir"))
        payload = report.to_dict()
        if payload["trust"] != "ed25519-verified":
            payload["ok"] = False
            msg = "receipt not ed25519-verified by configured trust root"
            if msg not in payload["errors"]:
                payload["errors"].append(msg)
        return payload
    if name == "science_inspect":
        d = Path(arguments["run_dir"])
        manifest = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        receipt = json.loads((d / "receipt.json").read_text(encoding="utf-8"))
        return {"task_id": manifest.get("task_id"), "agent": manifest.get("agent"),
                "model": manifest.get("model"), "head_hash": receipt.get("head_hash"),
                "scheme": receipt.get("scheme")}
    if name == "science_problems":
        return {"problems": [r.to_dict() for r in load_registry()]}
    if name.startswith("train_"):
        return _train_tool(name, arguments)
    raise ValueError(f"unknown tool {name!r}")


def handle(request: dict) -> dict:
    method = request.get("method", "")
    req_id = request.get("id")
    params = request.get("params") or {}
    try:
        if method == "initialize":
            result = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
                      "serverInfo": {"name": "science-kit", "version": "0.2.0.dev0"}}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            result = {"content": [{"type": "text",
                                   "text": json.dumps(_call(params.get("name", ""),
                                                            params.get("arguments") or {}))}]}
        elif method == "ping":
            result = {}
        else:
            return {"jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32601, "message": f"method not found: {method}"}}
    except Exception as exc:
        return {"jsonrpc": "2.0", "id": req_id,
                "error": {"code": -32000, "message": str(exc)}}
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def main(argv: list[str] | None = None) -> int:
    global TRUST_ROOT_PATH
    ap = argparse.ArgumentParser(description="Science MCP server (stdio JSON-RPC)")
    ap.add_argument("--pubkey", default=None, help="Ed25519 trust root PEM (or SCIENCE_PUBKEY_FILE)")
    args = ap.parse_args(argv)
    TRUST_ROOT_PATH = args.pubkey
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        response = handle(json.loads(line))
        sys.stdout.write(json.dumps(response) + "\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
