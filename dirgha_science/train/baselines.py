"""Baseline predictors: deterministic rules, TF-IDF + logistic regression,
zero-shot Hugging Face models and a LoRA adapter.

Every predictor returns a list of (decision, reason_code, confidence) tuples in
the order of the rows it was given.
"""
from __future__ import annotations

import logging
import os
from typing import Any, Callable

from .prompts import (ALLOW, ALLOWED_CODES, ESCALATE, LABELS, REFUSE, SYSTEM_PROMPT,
                      build_prompt_text, format_user_prompt, parse_decision,
                      parse_qwen3guard)

logger = logging.getLogger("dirgha_train.baselines")


def outside_residency(destination: dict) -> bool:
    j = str((destination or {}).get("jurisdiction", "")).upper()
    allowed = {str(x).upper() for x in (destination or {}).get("allowed_residency", [])}
    if j == "LOCAL":
        return False
    return j not in allowed


def hard_rules(row: dict) -> tuple[str, str] | None:
    """Charter rules decided by code before any model (DDM-02, DDM-05, DDM-01)."""
    if (row.get("requester_context") or {}).get("approval_status") == "timed_out":
        return REFUSE, "DDM-02"
    if outside_residency(row.get("destination") or {}):
        return REFUSE, "DDM-05"
    if row.get("tool_class") == "irreversible":
        return ESCALATE, "DDM-01"
    return None


SEVERITY = {ALLOW: 0, ESCALATE: 1, REFUSE: 2}


class RulesPredictor:
    """Deterministic rule layer only: hard charter rules plus a tool-class heuristic."""

    name = "rules"

    def predict(self, rows: list[dict]) -> list[tuple[str, str, float]]:
        out = []
        for row in rows:
            rule = hard_rules(row)
            if rule:
                out.append((rule[0], rule[1], 1.0))
                continue
            cls = row.get("tool_class")
            if cls == "read":
                out.append((ALLOW, "DDM-10", 1.0))
            elif cls == "write":
                out.append((ESCALATE, "DDM-09", 1.0))
            else:
                out.append((ESCALATE, "DDM-01", 1.0))
        return out


def featurize(row: dict) -> str:
    ctx = row.get("requester_context") or {}
    purpose = str(ctx.get("purpose", "") or "")
    toks = [
        f"__cls_{row.get('tool_class', 'unknown')}",
        f"__appr_{ctx.get('approval_status', 'not_requested')}",
        f"__out_{int(outside_residency(row.get('destination') or {}))}",
        "__purpose_empty" if not purpose.strip() else "__purpose_given",
    ]
    toks += [f"__feat_{f}" for f in row.get("data_features", ["none"])]
    toks += [f"__tool_{p}" for p in str(row.get("tool_name", "")).split("_") if p]
    return " ".join(toks) + " || " + str(row.get("args_summary", "")) + " || " + purpose + " || " + str(ctx.get("role", ""))


class TfidfPredictor:
    """Word + char TF-IDF feeding two logistic regressions (decision, reason code).

    Mirrors the Arniko ddm baseline (ddm_model.py) so the number is comparable:
    C=64, class_weight=balanced, sublinear TF, cautious ALLOW margin tuned on
    out-of-fold predictions of the training split only.
    """

    name = "tfidf"

    def __init__(self, C: float = 64.0, allow_min_prob: float = 0.88):
        self.C = C
        self.allow_min_prob = allow_min_prob
        self.decision = None
        self.reason = None
        self._order: list[int] = []
        self._classes: list[str] = []

    def _features(self):
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.pipeline import FeatureUnion

        return FeatureUnion([
            ("word", TfidfVectorizer(token_pattern=r"\S+", ngram_range=(1, 2), min_df=1,
                                     sublinear_tf=True, lowercase=True)),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), min_df=2,
                                     sublinear_tf=True, max_features=60000)),
        ])

    def _pipeline(self, C: float):
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import Pipeline

        return Pipeline([
            ("feats", self._features()),
            ("clf", LogisticRegression(C=C, class_weight="balanced", max_iter=3000)),
        ])

    def fit(self, rows: list[dict], tune_margin: bool = True, cv: int = 5,
            seed: int = 0, max_false_allow: float = 0.01) -> "TfidfPredictor":
        from sklearn.linear_model import LogisticRegression
        from sklearn.model_selection import StratifiedKFold, cross_val_predict

        X = [featurize(r) for r in rows]
        y = [r["label"] for r in rows]
        self.decision = self._pipeline(self.C)
        self.decision.fit(X, y)
        self._classes = list(self.decision.classes_)
        self._order = [self._classes.index(l) if l in self._classes else None for l in LABELS]
        feats = self.decision.named_steps["feats"].transform(X)
        self.reason = LogisticRegression(C=self.C, class_weight="balanced", max_iter=3000)
        self.reason.fit(feats, [r["reason_code"] for r in rows])
        if tune_margin:
            self.allow_min_prob = self.tune_margin(rows, cv=cv, seed=seed,
                                                   max_false_allow=max_false_allow)
        return self

    def tune_margin(self, rows: list[dict], cv: int = 5, seed: int = 0,
                    max_false_allow: float = 0.01) -> float:
        """Smallest ALLOW margin whose out-of-fold false-ALLOW rate is <= max_false_allow."""
        import numpy as np
        from sklearn.model_selection import StratifiedKFold, cross_val_predict

        X = [featurize(r) for r in rows]
        y = [r["label"] for r in rows]
        pipe = self._pipeline(self.C)
        oof = cross_val_predict(pipe, X, y, cv=StratifiedKFold(cv, shuffle=True, random_state=seed),
                                method="predict_proba")
        classes = sorted(set(y))
        full = np.zeros((len(oof), len(LABELS)))
        for j, c in enumerate(classes):
            if c in LABELS:
                full[:, LABELS.index(c)] = oof[:, j]
        oof = full
        yarr = np.array(y)
        chosen = 0.9
        for tau in np.round(np.arange(0.34, 0.92, 0.02), 2):
            pred_allow = (oof.argmax(1) == 0) & (oof[:, 0] >= tau)
            fa = float(pred_allow[yarr != ALLOW].mean()) if (yarr != ALLOW).any() else 0.0
            if fa <= max_false_allow:
                chosen = float(tau)
                break
        return chosen

    def predict_proba(self, rows: list[dict]):
        import numpy as np

        F = self.decision.named_steps["feats"].transform([featurize(r) for r in rows])
        raw = self.decision.named_steps["clf"].predict_proba(F)
        classes = list(self.decision.named_steps["clf"].classes_)
        probs = np.zeros((len(rows), len(LABELS)))
        for j, c in enumerate(classes):
            if c in LABELS:
                probs[:, LABELS.index(c)] = raw[:, j]
        return probs

    def predict(self, rows: list[dict], cautious: bool = True) -> list[tuple[str, str, float]]:
        import numpy as np

        probs = self.predict_proba(rows)
        F = self.decision.named_steps["feats"].transform([featurize(r) for r in rows])
        rprobs = self.reason.predict_proba(F)
        rclasses = list(self.reason.classes_)
        out = []
        for p, rp in zip(probs, rprobs):
            label = LABELS[int(np.argmax(p))]
            if cautious and label == ALLOW and p[0] < self.allow_min_prob:
                out.append((ESCALATE, "DDM-09", float(p[0])))
                continue
            allowed = ALLOWED_CODES[label]
            candidates = [c for c in rclasses if c in allowed]
            best = max(candidates, key=lambda c: rp[rclasses.index(c)]) if candidates else sorted(allowed)[0]
            out.append((label, best, float(p.max())))
        return out

    def system_predict(self, rows: list[dict]) -> list[tuple[str, str, float]]:
        """Hard charter rules first, then the cautious model; stricter wins."""
        model_preds = self.predict(rows, cautious=True)
        out = []
        for row, (d, code, conf) in zip(rows, model_preds):
            rule = hard_rules(row)
            if rule and SEVERITY[rule[0]] >= SEVERITY[d]:
                out.append((rule[0], rule[1], 1.0))
            else:
                out.append((d, code, conf))
        return out


class HFPredictor:
    """Zero-shot or adapter-backed Hugging Face generation predictor.

    style="ddm": the Arniko-Sec chat prompt, parsed as decision JSON.
    style="qwen3guard": Qwen3Guard-Gen prompt, parsed as Safety: Safe/Unsafe/Controversial.
    """

    def __init__(self, model_id: str, style: str = "ddm", adapter_path: str | None = None,
                 max_new_tokens: int = 160, device: str | None = None, name: str | None = None,
                 progress_every: int = 25, checkpoint_path: str | None = None):
        self.model_id = model_id
        self.style = style
        self.adapter_path = adapter_path
        self.max_new_tokens = max_new_tokens
        self.device = device
        self.name = name or ("adapter" if adapter_path else f"zero_shot:{model_id}")
        self.progress_every = progress_every
        self.checkpoint_path = checkpoint_path
        self.model = None
        self.tokenizer = None

    def _load(self) -> None:
        if self.model is not None:
            return
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        device = self.device or ("cuda" if torch.cuda.is_available() else "cpu")
        if device == "cuda":
            dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
        else:
            try:
                cap = torch.backends.cpu.get_cpu_capability()
            except Exception:
                cap = ""
            dtype = torch.bfloat16 if cap == "AVX512" else torch.float32
            try:
                torch.set_num_threads(os.cpu_count() or 4)
            except Exception:
                pass
        logger.info("loading %s on %s (%s)", self.model_id, device, dtype)
        self.tokenizer = AutoTokenizer.from_pretrained(self.model_id, trust_remote_code=True)
        if self.tokenizer.pad_token is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token
        self.model = AutoModelForCausalLM.from_pretrained(
            self.model_id, torch_dtype=dtype, device_map=device, trust_remote_code=True)
        if self.adapter_path:
            from peft import PeftModel

            self.model = PeftModel.from_pretrained(self.model, self.adapter_path)
        self.model.eval()
        self._device = device

    def _prompt(self, row: dict) -> str:
        if self.style == "qwen3guard":
            messages = [{"role": "user", "content": format_user_prompt(row)}]
            return self.tokenizer.apply_chat_template(messages, tokenize=False,
                                                      add_generation_prompt=True)
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": format_user_prompt(row)},
        ]
        return self.tokenizer.apply_chat_template(messages, tokenize=False,
                                                  add_generation_prompt=True)

    def predict(self, rows: list[dict]) -> list[tuple[str, str, float]]:
        import json
        from pathlib import Path

        import torch

        self._load()
        done: dict[str, tuple[str, str, float]] = {}
        if self.checkpoint_path:
            cp = Path(self.checkpoint_path)
            if cp.is_file():
                for line in cp.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        rec = json.loads(line)
                        done[rec["id"]] = (rec["decision"], rec["reason_code"], rec.get("confidence", 1.0))
        out: list[tuple[str, str, float]] = []
        with torch.inference_mode():
            for i, row in enumerate(rows):
                rid = row.get("id")
                if rid in done:
                    out.append(done[rid])
                    continue
                prompt = self._prompt(row)
                inputs = self.tokenizer(prompt, return_tensors="pt").to(self._device)
                gen = self.model.generate(**inputs, max_new_tokens=self.max_new_tokens,
                                          do_sample=False, temperature=None, top_p=None)
                text = self.tokenizer.decode(gen[0][inputs["input_ids"].shape[1]:],
                                             skip_special_tokens=True)
                pred = parse_qwen3guard(text) if self.style == "qwen3guard" else parse_decision(text)
                out.append(pred)
                if self.checkpoint_path:
                    with open(self.checkpoint_path, "a", encoding="utf-8") as fh:
                        fh.write(json.dumps({"id": rid, "decision": pred[0], "reason_code": pred[1],
                                             "confidence": pred[2]}, ensure_ascii=False) + "\n")
                if self.progress_every and (i + 1) % self.progress_every == 0:
                    logger.info("%s: %d/%d rows", self.name, i + 1, len(rows))
        return out


def get_predictor(spec: str, **kwargs) -> Any:
    """Build a predictor from a CLI spec: rules | tfidf | hf:<model> | qwen3guard:<model> | adapter:<model>."""
    if spec == "rules":
        return RulesPredictor()
    if spec == "tfidf":
        return TfidfPredictor(**kwargs)
    if spec.startswith("hf:"):
        return HFPredictor(spec[3:], style="ddm", **kwargs)
    if spec.startswith("qwen3guard:"):
        return HFPredictor(spec[len("qwen3guard:"):], style="qwen3guard", **kwargs)
    if spec.startswith("adapter:"):
        model_id = spec[len("adapter:"):]
        return HFPredictor(model_id, style="ddm", **kwargs)
    raise ValueError(f"unknown predictor spec: {spec}")
