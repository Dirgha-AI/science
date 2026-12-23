"""Deterministic core of packaging a run for reproduction.

Given the artifacts a run wrote and the trust verdict ``verify`` printed, build
the package index (member digests plus one index digest) and say whether the
package a reader receives is the package that was built.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

REQUIRED = ("run.json", "evidence-map.json", "manifest.json", "receipt.json")
TRUSTED = frozenset({"ed25519-verified", "hmac-verified"})


def _text(value: Any) -> str:
    return " ".join(str(value or "").split())


def _digest(body: str) -> str:
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def run(case: dict[str, Any]) -> dict[str, Any]:
    trust = _text(case.get("trust"))
    if not trust:
        raise ValueError("no trust level: a package records what verify said")
    if trust not in TRUSTED:
        raise ValueError(f"refusing trust {trust!r}: a package needs a verified receipt")

    artifacts = {str(name): str(body) for name, body in (case.get("run") or {}).items()}
    missing = [name for name in REQUIRED if name not in artifacts]
    if missing:
        raise ValueError(f"missing {', '.join(missing)}: a package without them is a log")

    environment = case.get("environment") or {}
    if not _text(environment.get("python")) or not _text(environment.get("platform")):
        raise ValueError("no environment lock: the package must name the interpreter and platform")

    digests = {name: _digest(body) for name, body in sorted(artifacts.items())}
    declared = {str(name): str(value) for name, value in (case.get("declared") or {}).items()} or digests
    mismatch = sorted(name for name in digests if declared.get(name) != digests[name])
    index = _digest(json.dumps(digests, sort_keys=True, separators=(",", ":")))

    return {
        "verified": not mismatch,
        "mismatch": mismatch,
        "member_count": len(digests),
        "members": sorted(digests),
        "index_sha256": index,
        "trust": trust,
        "environment": {
            "python": _text(environment.get("python")),
            "platform": _text(environment.get("platform")),
        },
    }
