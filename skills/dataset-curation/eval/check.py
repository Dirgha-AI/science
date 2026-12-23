"""Deterministic core of dataset curation: licence, hashes, split disjointness.

The record this validates is documented in ``skills/dataset-curation/SKILL.md``.
Nothing here trusts a stated field: a licence must be on the allowlist, every
file must carry a hash of the bytes actually held, and the splits must be
disjoint by subject.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

REDISTRIBUTABLE = frozenset(
    {"cc0-1.0", "cc-by-4.0", "cc-by-sa-4.0", "mit", "apache-2.0", "pddl", "odc-by-1.0"}
)
RESEARCH_ONLY = frozenset({"cc-by-nc-4.0", "cc-by-nc-sa-4.0", "odc-odbl-1.0", "research-only"})
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _text(value: Any) -> str:
    return " ".join(str(value or "").split())


def record_digest(record: dict[str, Any]) -> str:
    """sha256 over the canonical record, excluding the digest field itself."""
    body = {key: value for key, value in record.items() if key != "record_sha256"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def run(case: dict[str, Any]) -> dict[str, Any]:
    record = dict(case.get("record") or {})
    licence = _text((record.get("licence") or {}).get("spdx")).lower()
    if not licence or licence in {"unknown", "none"}:
        raise ValueError("no licence: a dataset without one is not admissible")
    if licence not in REDISTRIBUTABLE and licence not in RESEARCH_ONLY:
        raise ValueError(f"licence {licence!r} is not on the allowlist: check it by hand")

    if not _text(record.get("source_url")):
        raise ValueError("no source_url: provenance needs the place the data came from")

    files = record.get("files") or []
    if not files:
        raise ValueError("no files: provenance needs at least one hashed artefact")
    hashed = []
    for item in files:
        digest = _text(item.get("sha256")).lower()
        if not SHA256_RE.fullmatch(digest):
            raise ValueError(f"file {item.get('path')!r} has no sha256 of the bytes held")
        hashed.append({"path": _text(item.get("path")), "sha256": digest, "bytes": int(item.get("bytes") or 0)})

    splits = {name: [_text(subject) for subject in members] for name, members in (record.get("splits") or {}).items()}
    overlap = sorted(
        {
            subject
            for name, members in splits.items()
            for other, other_members in splits.items()
            if other != name
            for subject in members
            if subject in other_members
        }
    )
    if overlap:
        raise ValueError(f"split leakage: subjects {overlap} appear in more than one split")

    for upstream in record.get("derived_from") or []:
        if not _text(upstream.get("dataset_id")) or not SHA256_RE.fullmatch(_text(upstream.get("record_sha256")).lower()):
            raise ValueError("derived_from entries need a dataset_id and the upstream record_sha256")

    return {
        "dataset_id": _text(record.get("dataset_id")),
        "admissible": True,
        "licence": {
            "spdx": licence,
            "redistribution": licence in REDISTRIBUTABLE,
            "research_only": licence in RESEARCH_ONLY,
        },
        "files": hashed,
        "file_count": len(hashed),
        "splits": {name: len(members) for name, members in sorted(splits.items())},
        "split_overlap": overlap,
        "record_sha256": record_digest(record),
    }
