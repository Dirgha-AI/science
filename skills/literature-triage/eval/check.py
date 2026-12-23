"""Deterministic core of literature triage: partition, dedupe, rank.

The retraction step and the identity step are the engine's own functions
(``labs/retractions.partition_sources``, ``labs/deepresearch.identity_key``), so
this checker measures the contract the skill tells an agent to follow rather
than a private re-implementation of it.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dirgha_science.labs.deepresearch import identity_key  # noqa: E402
from dirgha_science.labs.retractions import partition_sources  # noqa: E402

PEER_REVIEWED = frozenset({"journal", "conference"})


def _text(value: Any) -> str:
    return " ".join(str(value or "").split())


def _venue_rank(record: dict[str, Any]) -> int:
    return 0 if _text(record.get("venue_type")).lower() in PEER_REVIEWED else 1


def run(case: dict[str, Any]) -> dict[str, Any]:
    rank_rule = _text(case.get("rank_rule", "peer-reviewed-then-citations"))
    if not rank_rule:
        raise ValueError("no ranking rule: a triage records the rule it ranked by")

    records = [dict(item) for item in case.get("sources", [])]
    kept, excluded = partition_sources(records)

    merged: dict[str, dict[str, Any]] = {}
    for record in kept:
        key = identity_key(record)
        if key in merged:
            merged[key]["sources"].append(_text(record.get("source") or record.get("url")))
            merged[key]["merged"] += 1
            continue
        merged[key] = {
            "identity": key,
            "title": _text(record.get("title")),
            "doi": _text(record.get("doi")),
            "venue_type": _text(record.get("venue_type")),
            "citations": int(record.get("citations") or 0),
            "sources": [_text(record.get("source") or record.get("url"))],
            "merged": 1,
        }

    ranked = sorted(
        merged.values(), key=lambda item: (_venue_rank(item), -item["citations"], item["title"])
    )
    return {
        "rank_rule": rank_rule,
        "counts": {
            "found": len(records),
            "kept": len(ranked),
            "excluded": len(excluded),
            "merged": sum(item["merged"] for item in ranked),
        },
        "kept": ranked,
        "excluded": [item.to_dict() for item in excluded],
    }
