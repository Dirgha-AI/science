"""Deterministic core of a referee response: completeness and evidence grounding.

Every referee comment needs exactly one point, every point needs at least one
evidence id that exists in the run's evidence map, and a declined point still
has to cite the record that justifies declining.
"""

from __future__ import annotations

from typing import Any

VERDICTS = frozenset({"accepted", "partly-accepted", "declined"})


def _text(value: Any) -> str:
    return " ".join(str(value or "").split())


def run(case: dict[str, Any]) -> dict[str, Any]:
    comments = list(case.get("comments") or [])
    points = list(case.get("points") or [])
    evidence_map = case.get("evidence_map") or {}

    comment_ids = [_text(comment.get("id")) for comment in comments]
    if not comment_ids:
        raise ValueError("no comments: there is nothing to answer")
    if any(not cid for cid in comment_ids):
        raise ValueError("a comment has no id: the referee's numbering is the mapping key")
    if len(set(comment_ids)) != len(comment_ids):
        raise ValueError("duplicate comment ids: two comments cannot share a key")

    answered = [_text(point.get("comment_id")) for point in points]
    unanswered = [cid for cid in comment_ids if cid not in answered]
    if unanswered:
        raise ValueError(f"unanswered comments {unanswered}: every comment gets a point")
    stray = [cid for cid in answered if cid not in comment_ids]
    if stray:
        raise ValueError(f"points for comments that do not exist: {stray}")

    resolved: list[dict[str, Any]] = []
    for point in points:
        cid = _text(point.get("comment_id"))
        verdict = _text(point.get("verdict")).lower()
        if verdict not in VERDICTS:
            raise ValueError(f"{cid}: verdict {verdict!r} is not one of {sorted(VERDICTS)}")
        if not _text(point.get("text")):
            raise ValueError(f"{cid}: the point has no text")
        evidence_ids = [_text(item) for item in (point.get("evidence_ids") or []) if _text(item)]
        if not evidence_ids:
            if verdict == "declined":
                raise ValueError(f"{cid}: a declined point still needs an evidence id naming why")
            raise ValueError(f"{cid}: no evidence id — every point cites the record it rests on")
        unknown = [item for item in evidence_ids if item not in evidence_map]
        if unknown:
            raise ValueError(f"{cid}: unresolved evidence ids {unknown} — not in the evidence map")
        resolved.append(
            {
                "comment_id": cid,
                "verdict": verdict,
                "evidence_ids": evidence_ids,
                "change": _text((point.get("change") or {}).get("where")),
            }
        )

    return {
        "revision": _text(case.get("revision") or "R1"),
        "points": resolved,
        "unanswered": [],
        "counts": {
            "comments": len(comment_ids),
            "points": len(resolved),
            "declined": sum(1 for point in resolved if point["verdict"] == "declined"),
        },
    }
