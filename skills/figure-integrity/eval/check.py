"""Deterministic core of figure integrity: every number tied to its record.

Findings are ordered by panel, then claim, then kind, so two runs of the check
produce the same list in the same order and a diff means a real change.
"""

from __future__ import annotations

from typing import Any

REL_TOLERANCE = 1e-3
ABS_TOLERANCE = 1e-9


def _text(value: Any) -> str:
    return " ".join(str(value or "").split())


def _closes(stated: float, recorded: float) -> bool:
    return abs(stated - recorded) <= max(ABS_TOLERANCE, REL_TOLERANCE * abs(recorded))


def run(case: dict[str, Any]) -> dict[str, Any]:
    figure = case.get("figure") or {}
    evidence_map = case.get("evidence_map") or {}
    excluded = {_text(item.get("doi")).lower() for item in (case.get("excluded_sources") or [])}

    findings: list[dict[str, Any]] = []
    checked = 0
    for panel in figure.get("panels") or []:
        panel_id = _text(panel.get("id"))
        for claim in panel.get("claims") or []:
            checked += 1
            text = _text(claim.get("text"))
            record_id = _text(claim.get("record_id"))
            if not record_id:
                findings.append({"panel": panel_id, "claim": text, "kind": "unrecorded-claim"})
                continue
            record = evidence_map.get(record_id)
            if record is None:
                findings.append(
                    {"panel": panel_id, "claim": text, "kind": "unknown-record", "record_id": record_id}
                )
                continue
            if bool(record.get("retracted")) or _text(record.get("doi")).lower() in excluded:
                findings.append(
                    {"panel": panel_id, "claim": text, "kind": "retracted-citation", "record_id": record_id}
                )
                continue
            recorded = record.get("value")
            stated = claim.get("value")
            if recorded is None or stated is None:
                continue
            if not _closes(float(stated), float(recorded)):
                findings.append(
                    {
                        "panel": panel_id,
                        "claim": text,
                        "kind": "value-mismatch",
                        "record_id": record_id,
                        "stated": float(stated),
                        "recorded": float(recorded),
                    }
                )
                continue
            if _text(claim.get("unit")).lower() != _text(record.get("unit")).lower():
                findings.append(
                    {
                        "panel": panel_id,
                        "claim": text,
                        "kind": "unit-mismatch",
                        "record_id": record_id,
                        "stated_unit": _text(claim.get("unit")),
                        "recorded_unit": _text(record.get("unit")),
                    }
                )

    return {
        "figure_id": _text(figure.get("figure_id")),
        "findings": findings,
        "finding_count": len(findings),
        "checked_claims": checked,
        "ok": not findings,
    }
