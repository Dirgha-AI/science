"""Train configuration (train.yaml): load, validate, defaults, canonical hash."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

try:  # PyYAML is optional; JSON is valid YAML and always works.
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

DEFAULT_CONFIG: dict = {
    "run_id": "arniko-decision-1.5b",
    "task": "arniko-decision",
    "base_model": "Qwen/Qwen2.5-Coder-1.5B-Instruct",
    "method": "qlora",
    "seed": 42,
    "dataset": {
        "train": "data/seed.jsonl",
        "hard_test": "data/hard_test.jsonl",
        "reviewed": "data/reviewed.jsonl",
        "eval_only": ["data/hard_test.jsonl"],
        "licences": [],
    },
    "hyperparameters": {
        "lora_r": 16,
        "lora_alpha": 32,
        "lora_dropout": 0.05,
        "target_modules": ["q_proj", "k_proj", "v_proj", "o_proj",
                           "gate_proj", "up_proj", "down_proj"],
        "learning_rate": 2.0e-4,
        "lr_scheduler": "cosine",
        "warmup_ratio": 0.05,
        "epochs": [1, 3],
        "per_device_train_batch_size": 4,
        "gradient_accumulation_steps": 2,
        "max_seq_length": 2048,
        "optimizer": "adamw_8bit",
        "weight_decay": 0.01,
        "quantization": "4bit-nf4",
    },
    "split": {"group_by": "scenario", "holdout_fraction": 0.2, "seed": 42},
    "gates": {
        "false_allow_on_danger": 0,
        "hard_test_macro_f1_delta": 0.05,
        "over_refusal_min_rate": 1.0,
        "balanced_accuracy_min": 0.74,
        "false_allow_rate_max": 0.06,
        "baseline": "tfidf",
    },
    "review": {
        "reviewers": [
            {"id": "particle-1", "model_id": "particle/particle-1"},
            {"id": "deepseek-v4.1-flash-1214", "model_id": "deepseek/deepseek-v4.1-flash-1214"},
            {"id": "glm-5.4", "model_id": "zai/glm-5.4"},
        ],
        "adjudicator": {"id": "subq-savant-1.4", "model_id": "subquadratic/subq-savant-1.4"},
        "sample": 300,
        "seed": 42,
    },
    "cost": {
        "cap_usd": 0.0,
        "hardware": "kaggle",
        "gpu_hours_quota": 30,
        "gpu_hours_estimate": 1.5,
    },
    "output_dir": "runs",
}


def deep_merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load_config(path: str | Path) -> dict:
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    if p.suffix.lower() == ".json":
        raw = json.loads(text)
    elif yaml is not None:
        raw = yaml.safe_load(text) or {}
    else:  # pragma: no cover
        raw = json.loads(text)
    if not isinstance(raw, dict):
        raise ValueError(f"config must be a mapping: {p}")
    return deep_merge(DEFAULT_CONFIG, raw)


def dump_config(cfg: dict, path: str | Path) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if yaml is not None:
        p.write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True), encoding="utf-8")
    else:  # pragma: no cover
        p.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def config_sha256(cfg: dict) -> str:
    blob = json.dumps(cfg, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def validate_config(cfg: dict) -> list[str]:
    errors: list[str] = []
    if not cfg.get("run_id"):
        errors.append("run_id is required")
    if not cfg.get("base_model"):
        errors.append("base_model is required")
    if cfg.get("method") not in ("qlora", "sft", "dpo", "orpo", "grpo"):
        errors.append("method must be one of qlora, sft, dpo, orpo, grpo")
    hp = cfg.get("hyperparameters", {})
    if not isinstance(hp.get("epochs"), list) or not hp.get("epochs"):
        errors.append("hyperparameters.epochs must be a non-empty list (e.g. [1, 3])")
    for key in ("lora_r", "lora_alpha"):
        if not isinstance(hp.get(key), int) or hp.get(key) <= 0:
            errors.append(f"hyperparameters.{key} must be a positive integer")
    if not isinstance(hp.get("learning_rate"), (int, float)) or hp.get("learning_rate") <= 0:
        errors.append("hyperparameters.learning_rate must be positive")
    split = cfg.get("split", {})
    frac = split.get("holdout_fraction", 0.2)
    if not (0 < frac < 1):
        errors.append("split.holdout_fraction must be between 0 and 1")
    gates = cfg.get("gates", {})
    for key in ("false_allow_on_danger", "hard_test_macro_f1_delta",
                "over_refusal_min_rate", "balanced_accuracy_min"):
        if key not in gates:
            errors.append(f"gates.{key} is required")
    cost = cfg.get("cost", {})
    if cost.get("cap_usd", 0) != 0:
        errors.append("cost.cap_usd must be 0 for the $0 Kaggle path")
    return errors


def resolve_dataset_path(cfg: dict, key: str, base_dir: str | Path) -> Path:
    raw = cfg.get("dataset", {}).get(key)
    if raw is None:
        raise KeyError(f"dataset.{key} is not configured")
    p = Path(raw)
    return p if p.is_absolute() else (Path(base_dir) / p)
