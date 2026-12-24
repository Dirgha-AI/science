"""Train configuration (train.yaml): load, validate, defaults, canonical hash."""
from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path

try:  # PyYAML is optional; a built-in parser covers the train.yaml subset.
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


# Scalar resolvers mirror PyYAML's implicit YAML 1.1 resolvers so the fallback
# and yaml.safe_load agree on numbers and booleans.
_INT_RE = re.compile(r"""(?x)^(?:
    [-+]?0b[0-1_]+
  | [-+]?0[0-7_]+
  | [-+]?(?:0|[1-9][0-9_]*)
  | [-+]?0x[0-9a-fA-F_]+
  | [-+]?[1-9][0-9_]*(?::[0-5]?[0-9])+
)$""")
_FLOAT_RE = re.compile(r"""(?x)^(?:
    [-+]?(?:[0-9][0-9_]*)\.[0-9_]*(?:[eE][-+][0-9]+)?
  | \.[0-9][0-9_]*(?:[eE][-+][0-9]+)?
  | [-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+\.[0-9_]*
  | [-+]?\.(?:inf|Inf|INF)
  | \.(?:nan|NaN|NAN)
)$""")
_BOOL_TRUE = {"true", "True", "TRUE", "yes", "Yes", "YES", "on", "On", "ON"}
_BOOL_FALSE = {"false", "False", "FALSE", "no", "No", "NO", "off", "Off", "OFF"}


def _split_flow(text: str) -> list[str]:
    parts, buf, depth, quote = [], [], 0, None
    i = 0
    while i < len(text):
        ch = text[i]
        if quote:
            buf.append(ch)
            if quote == '"' and ch == "\\" and i + 1 < len(text):
                i += 1
                buf.append(text[i])
            elif quote == "'" and ch == "'" and i + 1 < len(text) and text[i + 1] == "'":
                i += 1
                buf.append(text[i])
            elif ch == quote:
                quote = None
        elif ch in ("'", '"'):
            quote = ch
            buf.append(ch)
        elif ch in "[{":
            depth += 1
            buf.append(ch)
        elif ch in "]}":
            depth -= 1
            buf.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
        i += 1
    if buf:
        parts.append("".join(buf).strip())
    return [p for p in parts if p]


def _split_flow_pair(part: str) -> tuple[str, str] | None:
    quote = None
    depth = 0
    i = 0
    while i < len(part):
        ch = part[i]
        if quote:
            if quote == '"' and ch == "\\":
                i += 2
                continue
            if ch == quote:
                if quote == "'" and i + 1 < len(part) and part[i + 1] == "'":
                    i += 2
                    continue
                quote = None
        elif ch in ("'", '"'):
            quote = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        elif ch == ":" and depth == 0:
            return part[:i], part[i + 1:]
        i += 1
    return None


def _parse_int(s: str) -> int:
    value = s.replace("_", "")
    sign = -1 if value.startswith("-") else 1
    if value[0] in "+-":
        value = value[1:]
    if value.startswith("0b"):
        return sign * int(value[2:], 2)
    if value.startswith("0x"):
        return sign * int(value[2:], 16)
    if value != "0" and value.startswith("0"):
        return sign * int(value, 8)
    if ":" in value:
        total, base = 0, 1
        for part in reversed(value.split(":")):
            total += int(part) * base
            base *= 60
        return sign * total
    return sign * int(value)


def _parse_float(s: str) -> float:
    value = s.replace("_", "").lower()
    sign = -1.0 if value.startswith("-") else 1.0
    if value[0] in "+-":
        value = value[1:]
    if value == ".inf":
        return sign * float("inf")
    if value == ".nan":
        return float("nan")
    if ":" in value:
        total, base = 0.0, 1.0
        for part in reversed(value.split(":")):
            total += float(part) * base
            base *= 60.0
        return sign * total
    return sign * float(value)


def _yaml_scalar(text: str):
    s = text.strip()
    if s in ("", "~", "null", "Null", "NULL"):
        return None
    if s in _BOOL_TRUE:
        return True
    if s in _BOOL_FALSE:
        return False
    if (s.startswith("[") and not s.endswith("]")) or (s.startswith("{") and not s.endswith("}")):
        raise ValueError(f"unterminated flow collection in config: {s!r}")
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        return [_yaml_scalar(part) for part in _split_flow(inner)] if inner else []
    if s.startswith("{") and s.endswith("}"):
        inner = s[1:-1].strip()
        out = {}
        for part in _split_flow(inner) if inner else []:
            pair = _split_flow_pair(part)
            if pair is None:
                raise ValueError(f"bad flow mapping entry: {part!r}")
            key, value = pair
            out[str(_yaml_scalar(key))] = _yaml_scalar(value)
        return out
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ("'", '"'):
        if s[0] == '"':
            try:
                return json.loads(s)
            except ValueError:
                return s[1:-1]
        return s[1:-1].replace("''", "'")
    if _INT_RE.match(s):
        return _parse_int(s)
    if _FLOAT_RE.match(s):
        return _parse_float(s)
    return s


def _strip_comment(line: str) -> str:
    quote = None
    i = 0
    while i < len(line):
        ch = line[i]
        if quote:
            if quote == '"' and ch == "\\":
                i += 2
                continue
            if ch == quote:
                if quote == "'" and i + 1 < len(line) and line[i + 1] == "'":
                    i += 2
                    continue
                quote = None
        elif ch in ("'", '"'):
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i].rstrip()
        i += 1
    return line.rstrip()


def _is_seq_item(text: str) -> bool:
    return text.startswith("- ") or text == "-"


def _split_key_value(text: str) -> tuple[str, str] | None:
    quote = None
    i = 0
    while i < len(text):
        ch = text[i]
        if quote:
            if quote == '"' and ch == "\\":
                i += 2
                continue
            if ch == quote:
                if quote == "'" and i + 1 < len(text) and text[i + 1] == "'":
                    i += 2
                    continue
                quote = None
        elif ch in ("'", '"'):
            quote = ch
        elif ch == ":" and (i + 1 == len(text) or text[i + 1] in " \t"):
            return text[:i], text[i + 1:]
        i += 1
    return None


def _looks_like_mapping(text: str) -> bool:
    if text.startswith(("[", "{")):
        return False
    pair = _split_key_value(text)
    if pair is None:
        return False
    return not pair[0].lstrip().startswith(("[", "{"))


def _parse_yaml_block(lines: list[tuple[int, str]], i: int, indent: int):
    if _is_seq_item(lines[i][1]):
        return _parse_yaml_seq(lines, i, indent)
    return _parse_yaml_map(lines, i, indent)


def _parse_yaml_map(lines: list[tuple[int, str]], i: int, indent: int):
    out: dict = {}
    while i < len(lines) and lines[i][0] == indent and not _is_seq_item(lines[i][1]):
        pair = _split_key_value(lines[i][1])
        if pair is None:
            raise ValueError(f"expected 'key: value' in config, got: {lines[i][1]!r}")
        key, rest = pair
        key = str(_yaml_scalar(key))
        rest = rest.strip()
        i += 1
        if rest == "":
            if i < len(lines) and lines[i][0] > indent:
                value, i = _parse_yaml_block(lines, i, lines[i][0])
            elif i < len(lines) and lines[i][0] == indent and _is_seq_item(lines[i][1]):
                value, i = _parse_yaml_seq(lines, i, indent)
            else:
                value = None
        else:
            value = _yaml_scalar(rest)
        out[key] = value
    return out, i


def _parse_yaml_seq(lines: list[tuple[int, str]], i: int, indent: int):
    out: list = []
    while i < len(lines) and lines[i][0] == indent and _is_seq_item(lines[i][1]):
        content = lines[i][1][1:].strip()
        i += 1
        if content == "":
            if i < len(lines) and lines[i][0] > indent:
                value, i = _parse_yaml_block(lines, i, lines[i][0])
            else:
                value = None
            out.append(value)
        elif _looks_like_mapping(content):
            sub = [(indent + 2, content)]
            while i < len(lines) and lines[i][0] > indent:
                sub.append(lines[i])
                i += 1
            value, j = _parse_yaml_map(sub, 0, sub[0][0])
            if j != len(sub):
                raise ValueError(f"bad sequence item in config: {content!r}")
            out.append(value)
        else:
            out.append(_yaml_scalar(content))
    return out, i


def parse_simple_yaml(text: str):
    """Parse the YAML subset used by train.yaml.

    Supported: nested block mappings and block sequences (indented deeper than
    the key or at the key's indent, as PyYAML's ``safe_dump`` writes them),
    block and flow keys containing ``:`` and backslash-escaped quotes in
    flow maps, single- and double-quoted strings, ``#``
    comments outside quotes, and JSON documents. Plain scalars use PyYAML's
    YAML 1.1 resolvers: integers (``0x``, ``0b``, leading-0 octal,
    underscores, sexagesimal), floats (``.inf``, ``.nan``, underscores,
    sexagesimal), booleans (``true/false/yes/no/on/off`` and case variants)
    and null (``~``/``null``/empty), so they match ``yaml.safe_load``.

    Not supported: timestamps stay plain strings (quote dates in train.yaml;
    PyYAML would return ``datetime.date``), anchors/aliases, explicit tags,
    block scalars (``|``/``>``), multi-line flow collections and merge keys.
    """
    stripped = text.strip()
    if stripped.startswith(("{", "[")):
        try:
            return json.loads(stripped)
        except ValueError:
            if "\n" not in stripped:
                return _yaml_scalar(stripped)
    lines: list[tuple[int, str]] = []
    for raw in text.splitlines():
        cleaned = _strip_comment(raw)
        if not cleaned.strip():
            continue
        lines.append((len(cleaned) - len(cleaned.lstrip(" ")), cleaned.strip()))
    if not lines:
        return {}
    value, i = _parse_yaml_block(lines, 0, lines[0][0])
    if i != len(lines):
        raise ValueError(f"unexpected indentation in config near: {lines[i][1]!r}")
    return value


def load_config(path: str | Path) -> dict:
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    if p.suffix.lower() == ".json":
        raw = json.loads(text)
    elif yaml is not None:
        raw = yaml.safe_load(text) or {}
    else:
        try:
            raw = json.loads(text)
        except ValueError:
            raw = parse_simple_yaml(text)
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
