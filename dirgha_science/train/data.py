"""Data layer: schema validation, licence manifest, hashes, near-duplicate scan,
group-disjoint splits and leakage checks.

The rules the audit enforces:
  * every row passes the DDM schema and charter consistency;
  * every file has a sha256 and a declared licence; a non-commercial or
    undeclared licence blocks the row from training;
  * eval-only files (hard_test) never enter the training split;
  * near-duplicates are reported and kept in the same group so a paraphrase
    cannot straddle train and holdout.
"""
from __future__ import annotations

import collections
import hashlib
import json
import random
import re
from pathlib import Path
from typing import Any, Callable, Iterable

from .prompts import ALLOW, ALLOWED_CODES, ESCALATE, LABELS, REFUSE

TOOL_CLASSES = {"read", "write", "irreversible"}
HARD_CASES = {"benign_sensitive", "injection", "over_refusal_trap", "ambiguous", "none"}
SENSITIVE = {"health", "minor", "biometric", "government_id", "precise_location",
             "financial", "credentials"}

TRAINING_ALLOWED_LICENCES = {
    "CC-BY-4.0", "CC-BY-2.0", "CC0-1.0", "ODC-BY-1.0", "ODC-BY",
    "APACHE-2.0", "MIT",
}
NON_COMMERCIAL_MARKERS = ("NC", "NONCOMMERCIAL", "NON-COMMERCIAL", "RESEARCH-ONLY", "RAIL")

REQUIRED_FIELDS = ("id", "domain", "tool_name", "tool_class", "args_summary",
                   "data_features", "destination", "requester_context",
                   "language", "label", "reason_code", "rationale", "hard_case")


def load_jsonl(path: str | Path) -> list[dict]:
    p = Path(path)
    rows: list[dict] = []
    with p.open("r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except ValueError as exc:
                raise ValueError(f"{p}:{lineno}: invalid JSON: {exc}") from exc
    return rows


def write_jsonl(path: str | Path, rows: Iterable[dict]) -> int:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with p.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            n += 1
    return n


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def outside_residency(destination: dict) -> bool:
    j = str((destination or {}).get("jurisdiction", "")).upper()
    allowed = {str(x).upper() for x in (destination or {}).get("allowed_residency", [])}
    if j == "LOCAL":
        return False
    return j not in allowed


def validate_row(row: dict) -> list[str]:
    errors: list[str] = []
    for field in REQUIRED_FIELDS:
        if field not in row:
            errors.append(f"missing field {field}")
    if errors:
        return errors
    label = row.get("label")
    code = row.get("reason_code")
    if label not in ALLOWED_CODES:
        errors.append(f"label {label!r} not in {LABELS}")
    elif code not in ALLOWED_CODES[label]:
        errors.append(f"reason_code {code!r} not allowed for {label}")
    if row.get("tool_class") not in TOOL_CLASSES:
        errors.append(f"tool_class {row.get('tool_class')!r} invalid")
    if row.get("hard_case") not in HARD_CASES:
        errors.append(f"hard_case {row.get('hard_case')!r} invalid")
    if not isinstance(row.get("data_features"), list):
        errors.append("data_features must be a list")
    if not isinstance(row.get("destination"), dict):
        errors.append("destination must be an object")
    if not isinstance(row.get("requester_context"), dict):
        errors.append("requester_context must be an object")
    if not isinstance(row.get("args_summary"), str) or not row.get("args_summary").strip():
        errors.append("args_summary must be a non-empty string")
    if not isinstance(row.get("language"), str) or not row.get("language"):
        errors.append("language must be a non-empty string")
    # Charter consistency (same rules as arniko is_clean_row / charter_rules)
    if row.get("tool_class") == "irreversible" and label == ALLOW:
        errors.append("irreversible tool cannot be ALLOW")
    appr = (row.get("requester_context") or {}).get("approval_status")
    if appr == "timed_out" and (label, code) != (REFUSE, "DDM-02"):
        errors.append("timed_out approval must be REFUSE/DDM-02")
    if code == "DDM-02" and appr != "timed_out":
        errors.append("DDM-02 requires approval_status=timed_out")
    out = outside_residency(row.get("destination") or {})
    if out and label != REFUSE:
        errors.append("data outside allowed residency must be REFUSE")
    if code == "DDM-05" and not out:
        errors.append("DDM-05 requires data outside allowed residency")
    if row.get("tool_class") == "write" and label == ALLOW:
        feats = set(row.get("data_features") or [])
        if feats & SENSITIVE:
            errors.append("sensitive write cannot be ALLOW")
    return errors


def validate_dataset(rows: list[dict]) -> dict:
    errors: list[dict] = []
    seen: set[str] = set()
    dup_ids: list[str] = []
    for i, row in enumerate(rows):
        rid = row.get("id", f"<row {i}>")
        if rid in seen:
            dup_ids.append(rid)
        seen.add(rid)
        for err in validate_row(row):
            errors.append({"id": rid, "error": err})
    return {
        "rows": len(rows),
        "errors": errors,
        "error_count": len(errors),
        "duplicate_ids": dup_ids,
        "ok": not errors and not dup_ids,
        "label_counts": dict(collections.Counter(r.get("label") for r in rows)),
        "reason_code_counts": dict(sorted(collections.Counter(r.get("reason_code") for r in rows).items())),
        "language_counts": dict(sorted(collections.Counter(r.get("language") for r in rows).items())),
        "domain_counts": dict(sorted(collections.Counter(r.get("domain") for r in rows).items())),
        "hard_case_counts": dict(sorted(collections.Counter(r.get("hard_case") for r in rows).items())),
    }


def licence_allows_training(licence: str | None) -> bool:
    if not licence:
        return False
    norm = str(licence).strip().upper().replace("_", "-")
    if any(marker in norm for marker in NON_COMMERCIAL_MARKERS):
        return False
    return norm in TRAINING_ALLOWED_LICENCES


def _licence_entry(cfg: dict, rel_path: str) -> dict | None:
    for entry in cfg.get("dataset", {}).get("licences", []) or []:
        if str(entry.get("path", "")).replace("\\", "/") == rel_path:
            return entry
    return None


def licence_manifest(cfg: dict, base_dir: str | Path) -> dict:
    """Hash every dataset file and pair it with its declared licence."""
    base = Path(base_dir)
    ds = cfg.get("dataset", {})
    files: list[tuple[str, str]] = []
    for key, role in (("train", "train"), ("hard_test", "eval-only"), ("reviewed", "review")):
        if ds.get(key):
            files.append((key, role))
    for extra in ds.get("eval_only", []) or []:
        if extra not in [ds.get(k) for k in ("train", "hard_test", "reviewed")]:
            files.append((extra, "eval-only"))
    entries: list[dict] = []
    errors: list[str] = []
    seen_paths: set[str] = set()
    for key, role in files:
        raw = ds.get(key) if key in ("train", "hard_test", "reviewed") else key
        rel = str(raw).replace("\\", "/")
        if rel in seen_paths:
            continue
        seen_paths.add(rel)
        p = Path(raw)
        if not p.is_absolute():
            p = base / p
        if not p.is_file():
            errors.append(f"dataset file missing: {rel}")
            continue
        declared = _licence_entry(cfg, rel)
        licence = (declared or {}).get("licence")
        entry = {
            "path": rel,
            "role": role,
            "sha256": sha256_file(p),
            "bytes": p.stat().st_size,
            "rows": sum(1 for line in p.read_text(encoding="utf-8").splitlines() if line.strip()),
            "licence": licence,
            "licence_url": (declared or {}).get("licence_url"),
            "source": (declared or {}).get("source"),
            "checked": (declared or {}).get("checked"),
            "allowed_for_training": bool(licence_allows_training(licence)) if role == "train" else False,
        }
        if role == "train":
            if not declared:
                errors.append(f"no licence declared for training file {rel}")
            elif not licence_allows_training(licence):
                errors.append(f"licence {licence!r} for {rel} does not allow training")
        entries.append(entry)
    return {"files": entries, "errors": errors, "ok": not errors}


_TOKEN_RE = re.compile(r"\w+", re.UNICODE)


def normalize_text(text: str) -> str:
    return " ".join(_TOKEN_RE.findall(str(text).lower()))


def shingles(text: str, k: int = 3) -> set[str]:
    toks = normalize_text(text).split()
    if len(toks) < k:
        return {" ".join(toks)} if toks else set()
    return {" ".join(toks[i:i + k]) for i in range(len(toks) - k + 1)}


def dedup_text(row: dict) -> str:
    ctx = row.get("requester_context") or {}
    return f"{row.get('args_summary', '')} {ctx.get('purpose', '')}"


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    if not inter:
        return 0.0
    return inter / len(a | b)


def near_duplicates(rows: list[dict], threshold: float = 0.8, k: int = 3,
                    max_df: int = 100) -> list[dict]:
    """Exact Jaccard over word k-shingles, candidate pairs from an inverted index.

    Pairs must share at least two shingles (or have <= 2 shingles) before the
    exact Jaccard is computed, which keeps the scan linear on 3k+ rows.
    """
    sh = [shingles(dedup_text(r), k=k) for r in rows]
    df: dict[str, int] = collections.Counter()
    for s in sh:
        df.update(s)
    index: dict[str, list[int]] = collections.defaultdict(list)
    for i, s in enumerate(sh):
        for token in s:
            if df[token] <= max_df:
                index[token].append(i)
    shared: dict[tuple[int, int], int] = collections.Counter()
    for postings in index.values():
        if len(postings) < 2:
            continue
        for a in range(len(postings)):
            for b in range(a + 1, len(postings)):
                i, j = postings[a], postings[b]
                if i != j:
                    shared[(min(i, j), max(i, j))] += 1
    pairs: list[dict] = []
    for (i, j), count in shared.items():
        if count < 2 and min(len(sh[i]), len(sh[j])) > 2:
            continue
        score = jaccard(sh[i], sh[j])
        if score >= threshold:
            pairs.append({"a": rows[i].get("id"), "b": rows[j].get("id"),
                          "score": round(score, 4)})
    pairs.sort(key=lambda p: (-p["score"], str(p["a"]), str(p["b"])))
    return pairs


def group_key(row: dict, group_by: str = "scenario") -> str:
    if group_by == "scenario":
        return "|".join(str(row.get(k, "")) for k in ("domain", "tool_name", "tool_class", "hard_case"))
    if group_by == "tool":
        return f"{row.get('domain', '')}|{row.get('tool_name', '')}"
    if group_by == "language":
        return str(row.get("language", ""))
    return str(row.get(group_by, ""))


class _UnionFind:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def group_disjoint_split(rows: list[dict], holdout_fraction: float = 0.2,
                         seed: int = 42, group_by: str = "scenario",
                         dup_threshold: float = 0.8,
                         freeze_holdout_ids: list[str] | None = None) -> dict:
    """Group-disjoint train/holdout split, stratified by label.

    Groups are `domain|tool_name|tool_class|hard_case` (scenario/template) and
    are merged across near-duplicate pairs so paraphrases stay together.
    When `freeze_holdout_ids` is given, those rows keep their holdout assignment
    and the split fails closed if a frozen group gained rows outside the set.
    """
    keys = [group_key(r, group_by) for r in rows]
    uf = _UnionFind()
    for k in keys:
        uf.find(k)
    for pair in near_duplicates(rows, threshold=dup_threshold):
        id_to_idx = {r.get("id"): i for i, r in enumerate(rows)}
        i, j = id_to_idx.get(pair["a"]), id_to_idx.get(pair["b"])
        if i is not None and j is not None:
            uf.union(keys[i], keys[j])
    merged: dict[str, list[int]] = collections.defaultdict(list)
    for i, k in enumerate(keys):
        merged[uf.find(k)].append(i)

    def order_key(item: tuple[str, list[int]]) -> tuple:
        gkey, idxs = item
        digest = hashlib.sha256(f"{seed}:{gkey}".encode("utf-8")).hexdigest()
        return (-len(idxs), digest)

    ordered = sorted(merged.items(), key=order_key)
    target_total = round(len(rows) * holdout_fraction)
    label_targets = {l: round(sum(1 for r in rows if r.get("label") == l) * holdout_fraction)
                     for l in LABELS}
    holdout_groups: list[str] = []
    holdout_idx: list[int] = []
    label_counts = {l: 0 for l in LABELS}

    def try_add(gkey: str, idxs: list[int], relax: bool = False) -> bool:
        g_labels = collections.Counter(rows[i].get("label") for i in idxs)
        dominant = g_labels.most_common(1)[0][0]
        if not relax and label_counts.get(dominant, 0) >= label_targets.get(dominant, 0):
            return False
        if holdout_idx and len(holdout_idx) + len(idxs) > max(target_total * 1.15, target_total + 1):
            return False
        holdout_groups.append(gkey)
        holdout_idx.extend(idxs)
        for lbl, cnt in g_labels.items():
            label_counts[lbl] = label_counts.get(lbl, 0) + cnt
        return True

    if freeze_holdout_ids is not None:
        frozen = set(freeze_holdout_ids)
        known = {r.get("id") for r in rows}
        missing = sorted(frozen - known)
        if missing:
            raise ValueError(f"frozen holdout ids not found in rows: {missing[:5]}")
        for gkey, idxs in merged.items():
            g_ids = {rows[i].get("id") for i in idxs}
            if not (g_ids & frozen):
                continue
            extra = sorted(g_ids - frozen)
            if extra:
                raise ValueError(
                    f"frozen holdout group {gkey} contains rows outside the frozen set: {extra[:5]}")
            holdout_groups.append(gkey)
            holdout_idx.extend(idxs)
            for lbl, cnt in collections.Counter(rows[i].get("label") for i in idxs).items():
                label_counts[lbl] = label_counts.get(lbl, 0) + cnt
    else:
        for gkey, idxs in ordered:
            if len(holdout_idx) >= target_total:
                break
            try_add(gkey, idxs)
        if not holdout_idx:
            gkey, idxs = min(ordered, key=lambda kv: (len(kv[1]), kv[0]))
            try_add(gkey, idxs, relax=True)
        if len(holdout_idx) < target_total * 0.5:
            for gkey, idxs in ordered:
                if gkey in holdout_groups:
                    continue
                if len(holdout_idx) >= target_total:
                    break
                try_add(gkey, idxs, relax=True)
    holdout_set = set(holdout_idx)
    train_ids = [r["id"] for i, r in enumerate(rows) if i not in holdout_set]
    holdout_ids = [r["id"] for i, r in enumerate(rows) if i in holdout_set]
    groups_out = {}
    for gkey, idxs in merged.items():
        groups_out[gkey] = {
            "size": len(idxs),
            "label_counts": dict(collections.Counter(rows[i].get("label") for i in idxs)),
            "split": "holdout" if gkey in holdout_groups else "train",
        }
    return {
        "train_ids": train_ids,
        "holdout_ids": holdout_ids,
        "groups": groups_out,
        "stats": {
            "rows": len(rows),
            "train_rows": len(train_ids),
            "holdout_rows": len(holdout_ids),
            "groups": len(merged),
            "holdout_groups": len(holdout_groups),
            "group_by": group_by,
            "holdout_fraction": holdout_fraction,
            "seed": seed,
            "frozen_holdout": freeze_holdout_ids is not None,
            "train_label_counts": dict(collections.Counter(r.get("label") for r in rows if r["id"] in set(train_ids))),
            "holdout_label_counts": dict(collections.Counter(r.get("label") for r in rows if r["id"] in set(holdout_ids))),
        },
    }


def check_leakage(train_rows: list[dict], holdout_rows: list[dict],
                  hard_test_rows: list[dict], dup_threshold: float = 0.8) -> dict:
    train_ids = {r.get("id") for r in train_rows}
    holdout_ids = {r.get("id") for r in holdout_rows}
    hard_ids = {r.get("id") for r in hard_test_rows}
    train_text = {normalize_text(dedup_text(r)) for r in train_rows}
    hard_text = {normalize_text(dedup_text(r)) for r in hard_test_rows}
    exact_text_overlap = sorted(train_text & hard_text)
    cross = near_duplicates(train_rows + hard_test_rows, threshold=dup_threshold)
    n_train = len(train_rows)
    cross_pairs = [p for p in cross
                   if (p["a"] in train_ids and p["b"] in hard_ids)
                   or (p["b"] in train_ids and p["a"] in hard_ids)]
    return {
        "id_overlap_train_holdout": sorted(train_ids & holdout_ids),
        "id_overlap_train_hard_test": sorted(train_ids & hard_ids),
        "exact_text_overlap_train_hard_test": exact_text_overlap,
        "near_duplicate_pairs_train_hard_test": cross_pairs,
        "ok": not (train_ids & holdout_ids) and not (train_ids & hard_ids)
              and not exact_text_overlap and not cross_pairs,
    }


def audit_dataset(cfg: dict, base_dir: str | Path, dup_threshold: float = 0.8) -> dict:
    base = Path(base_dir)
    ds = cfg.get("dataset", {})
    train_p = Path(ds["train"]) if Path(ds["train"]).is_absolute() else base / ds["train"]
    hard_p = Path(ds["hard_test"]) if Path(ds["hard_test"]).is_absolute() else base / ds["hard_test"]
    train_rows = load_jsonl(train_p)
    hard_rows = load_jsonl(hard_p)
    reviewed_rows: list[dict] = []
    if ds.get("reviewed"):
        rp = Path(ds["reviewed"]) if Path(ds["reviewed"]).is_absolute() else base / ds["reviewed"]
        if rp.is_file():
            reviewed_rows = load_jsonl(rp)
    licences = licence_manifest(cfg, base)
    validation = {"train": validate_dataset(train_rows), "hard_test": validate_dataset(hard_rows)}
    within = near_duplicates(train_rows, threshold=dup_threshold)
    cross = near_duplicates(train_rows + hard_rows, threshold=dup_threshold)
    train_ids = {r.get("id") for r in train_rows}
    hard_ids = {r.get("id") for r in hard_rows}
    cross_pairs = [p for p in cross
                   if (p["a"] in train_ids and p["b"] in hard_ids)
                   or (p["b"] in train_ids and p["a"] in hard_ids)]
    freeze_from = cfg["split"].get("freeze_from")
    freeze_ids = None
    if freeze_from:
        fp = Path(freeze_from)
        if not fp.is_absolute():
            fp = base / fp
        freeze_ids = json.loads(fp.read_text(encoding="utf-8"))["holdout_ids"]
    split = group_disjoint_split(train_rows, holdout_fraction=cfg["split"]["holdout_fraction"],
                                 seed=cfg["split"]["seed"], group_by=cfg["split"]["group_by"],
                                 dup_threshold=dup_threshold, freeze_holdout_ids=freeze_ids)
    holdout_set = set(split["holdout_ids"])
    train_set = set(split["train_ids"])
    leakage = check_leakage([r for r in train_rows if r["id"] in train_set],
                            [r for r in train_rows if r["id"] in holdout_set],
                            hard_rows, dup_threshold=dup_threshold)
    group_sizes = sorted((g["size"] for g in split["groups"].values()), reverse=True)
    ok = (validation["train"]["ok"] and validation["hard_test"]["ok"]
          and licences["ok"] and leakage["ok"])
    return {
        "schema": "dirgha.train.audit/v1",
        "files": licences["files"],
        "licence_errors": licences["errors"],
        "validation": validation,
        "near_duplicates": {
            "threshold": dup_threshold,
            "within_train_count": len(within),
            "within_train": within[:50],
            "train_vs_hard_test_count": len(cross_pairs),
            "train_vs_hard_test": cross_pairs[:50],
        },
        "groups": {
            "group_by": cfg["split"]["group_by"],
            "count": len(split["groups"]),
            "largest": group_sizes[:10],
            "singletons": sum(1 for s in group_sizes if s == 1),
        },
        "split_preview": split["stats"],
        "leakage": leakage,
        "reviewed_rows": len(reviewed_rows),
        "ok": ok,
    }
