"""Tamper-evident receipts for a ``research`` run.

``labs/receipts.py`` already signs canonical JSON with Ed25519; this module
does not add a second signing format, it points that writer at a run
manifest. Every artifact the ``research`` verb wrote is pinned in
``manifest.json`` by its sha256 and byte count, and ``receipt.json`` signs the
manifest.

Bare file digests are not enough on their own -- a manifest that has been
rewritten can pin anything. The receipt therefore binds the manifest by the
same ``payload_sha256``/signature pair ``sign_receipt`` already produces, so a
run is intact only when three things agree: the manifest on disk is the
manifest that was signed, the signature checks out against the key you supply,
and every pinned artifact still hashes to its pinned digest. ``verify_run``
names which of those broke.

``cryptography`` is imported lazily by ``labs/receipts.py``; building a
manifest and hashing artifacts need no third-party package, only signing and
signature verification do.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from .. import __version__
from .receipts import (
    canonical_json,
    sha256_hex,
    sign_receipt,
    verify_receipt,
)

MANIFEST_KIND = "dirgha-science/research-run"
MANIFEST_SCHEMA = "dirgha-science/research-manifest/1"
MANIFEST_NAME = "manifest.json"
RECEIPT_NAME = "receipt.json"
# The run payload. ``run_research`` writes it under this name; the manifest
# records the name it actually used so a rename is visible, not silent.
PRIMARY_ARTIFACT = "run.json"
ARTIFACT_CANDIDATES: tuple[str, ...] = (
    PRIMARY_ARTIFACT,
    "prompt.md",
    "evidence-map.json",
    "verify-report.json",
)

SIGNER_KEYS = ("payload_sha256", "algorithm")

# Failure reasons. Exact strings: an operator greps for these, and the tests
# assert on them, so a reworded message is a real change in the contract.
REASON_OK = "ok"
REASON_NO_MANIFEST = f"missing {MANIFEST_NAME}: nothing to bind the artifacts to"
REASON_NO_RECEIPT = (
    f"missing {RECEIPT_NAME}: the run has no signature "
    "(pass --key-file to the research verb to sign it)"
)
REASON_NOT_A_RUN = (
    f"not a research run: {MANIFEST_NAME} kind is not {MANIFEST_KIND}"
)
REASON_NO_KEY = "no verification key: pass --key-file or --pub-key-file"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _digest(path: Path, name: str) -> dict[str, Any]:
    data = path.read_bytes()
    return {"file": name, "sha256": sha256_hex(data), "bytes": len(data)}


def build_manifest(
    run_dir: str | Path,
    *,
    status: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Describe a run directory: its id, status and every pinned artifact.

    Only artifacts that exist are pinned, so a deferred run (``prompt.md`` and
    ``run.json``, no evidence map) produces a shorter manifest rather than a
    manifest with dangling entries.
    """

    out_dir = Path(run_dir)
    if not out_dir.is_dir():
        raise FileNotFoundError(f"run directory does not exist: {out_dir}")
    artifacts: list[dict[str, Any]] = []
    for name in ARTIFACT_CANDIDATES:
        path = out_dir / name
        if path.is_file():
            artifacts.append(_digest(path, name))
    if not artifacts:
        raise FileNotFoundError(
            f"no research artifacts in {out_dir}; expected one of "
            f"{', '.join(ARTIFACT_CANDIDATES)}"
        )
    present = {entry["file"] for entry in artifacts}
    primary = PRIMARY_ARTIFACT if PRIMARY_ARTIFACT in present else artifacts[0]["file"]
    return {
        "schema": MANIFEST_SCHEMA,
        "kind": MANIFEST_KIND,
        "run_id": out_dir.resolve().name,
        "status": status,
        "primary": primary,
        "dirgha_science_version": __version__,
        "created_at": created_at or _now(),
        "artifacts": artifacts,
    }


def write_manifest(
    run_dir: str | Path,
    *,
    status: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Write ``manifest.json`` into the run dir and return it."""

    manifest = build_manifest(run_dir, status=status, created_at=created_at)
    path = Path(run_dir) / MANIFEST_NAME
    path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def load_private_key(key_file: str | Path) -> Any:
    """Load an Ed25519 private key from a PEM or a 32-byte raw key file."""

    raw = Path(key_file).read_bytes()
    return _coerce_private_key(raw)


def _coerce_private_key(raw: bytes) -> Any:
    from ..receipts import _coerce_private_key as coerce

    return coerce(raw)


def _coerce_public_key(value: Any) -> Any:
    from ..receipts import _coerce_public_key as coerce

    return coerce(value)


def write_receipt(
    run_dir: str | Path,
    private_key: Any,
    *,
    status: str | None = None,
) -> dict[str, Any]:
    """Write ``manifest.json`` and sign it into ``receipt.json``.

    Returns the receipt. The manifest is written first and is what gets
    signed, so the file on disk and the signed payload are the same bytes by
    construction rather than by convention.
    """

    manifest = write_manifest(run_dir, status=status)
    receipt = sign_receipt(manifest, private_key)
    path = Path(run_dir) / RECEIPT_NAME
    path.write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return receipt


def _read_json(path: Path) -> tuple[Any, str | None]:
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except OSError as exc:
        return None, str(exc)
    except json.JSONDecodeError as exc:
        return None, f"not valid JSON: {exc}"


def _signed_body(receipt: Mapping[str, Any]) -> dict[str, Any]:
    payload = receipt.get("payload")
    if not isinstance(payload, Mapping):
        return {}
    return {k: v for k, v in payload.items() if k not in SIGNER_KEYS}


def verify_run(
    run_dir: str | Path,
    *,
    public_key: Any = None,
    private_key: Any = None,
) -> dict[str, Any]:
    """Re-derive a research run from files on disk. Never touches the network.

    ``public_key`` and ``private_key`` accept the forms
    ``dirgha_science.receipts`` accepts (key object, PEM bytes, 32 raw bytes);
    a private key is used only to derive its public half. With neither, the
    signature cannot be checked and verification fails rather than trusting
    the key embedded in the receipt.
    """

    out_dir = Path(run_dir)
    report: dict[str, Any] = {
        "ok": False,
        "reason": REASON_OK,
        "errors": [],
        "run_id": None,
        "key_id": None,
        "artifacts": [],
    }

    def fail(reason: str) -> dict[str, Any]:
        report["ok"] = False
        report["reason"] = reason
        report["errors"].append(reason)
        return report

    manifest_path, receipt_path = out_dir / MANIFEST_NAME, out_dir / RECEIPT_NAME
    if not manifest_path.is_file():
        return fail(REASON_NO_MANIFEST)
    manifest, error = _read_json(manifest_path)
    if error is not None:
        return fail(f"malformed {MANIFEST_NAME}: {error}")
    if not isinstance(manifest, Mapping) or manifest.get("kind") != MANIFEST_KIND:
        return fail(REASON_NOT_A_RUN)
    if not receipt_path.is_file():
        return fail(REASON_NO_RECEIPT)
    receipt, error = _read_json(receipt_path)
    if error is not None:
        return fail(f"malformed {RECEIPT_NAME}: {error}")
    if not isinstance(receipt, Mapping) or not isinstance(receipt.get("payload"), Mapping):
        return fail(f"malformed {RECEIPT_NAME}: no signed payload")

    report["run_id"] = manifest.get("run_id")

    # 1. The manifest on disk must be the manifest that was signed.
    signed = _signed_body(receipt)
    pinned_manifest_hash = receipt["payload"].get("payload_sha256")
    current_manifest_hash = sha256_hex(canonical_json(dict(manifest)))
    if signed != dict(manifest):
        return fail(
            "manifest mismatch: manifest.json is not the payload that was signed "
            f"(payload_sha256 {str(pinned_manifest_hash)[:12]} != "
            f"{current_manifest_hash[:12]})"
        )

    # 2. The signature must verify under the key the caller supplied.
    if public_key is None and private_key is None:
        return fail(REASON_NO_KEY)
    from ..receipts import derive_key_id, public_key_bytes

    if public_key is None:
        try:
            public_key = _coerce_private_key(private_key).public_key()
        except Exception as exc:  # noqa: BLE001 - an unusable key is a bad input
            return fail(f"unusable key: {exc}")
    try:
        verify_id = derive_key_id(public_key)
        pinned_id = derive_key_id(receipt.get("public_key"))
    except Exception as exc:  # noqa: BLE001
        return fail(f"unusable key: {exc}")
    report["key_id"] = verify_id
    if verify_id != pinned_id:
        return fail(
            "wrong key: receipt signed by "
            f"{pinned_id} but the verification key is {verify_id}"
        )
    if not verify_receipt(receipt, public_key=public_key):
        return fail("signature invalid: Ed25519 verification failed for the signed payload")

    # 3. Every pinned artifact must still hash to its pinned digest.
    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        return fail(f"malformed {MANIFEST_NAME}: no artifacts pinned")
    for entry in artifacts:
        if not isinstance(entry, Mapping):
            return fail(f"malformed {MANIFEST_NAME}: artifact entry is not an object")
        name = entry.get("file")
        if not isinstance(name, str) or not name or Path(name).is_absolute() or ".." in Path(name).parts:
            return fail(f"malformed {MANIFEST_NAME}: unsafe artifact name {name!r}")
        pinned_sha, pinned_bytes = entry.get("sha256"), entry.get("bytes")
        path = out_dir / name
        if not path.is_file():
            report["artifacts"].append({"file": name, "ok": False})
            return fail(f"missing artifact: {name} is pinned by the manifest but absent")
        data = path.read_bytes()
        current_sha = sha256_hex(data)
        entry_ok = current_sha == pinned_sha and len(data) == pinned_bytes
        report["artifacts"].append(
            {"file": name, "sha256": current_sha, "bytes": len(data), "ok": entry_ok}
        )
        if len(data) != pinned_bytes:
            return fail(
                f"size mismatch: {name} is {len(data)} bytes, the signed manifest pins {pinned_bytes}"
            )
        if current_sha != pinned_sha:
            return fail(
                f"sha256 mismatch: {name} hashes to {current_sha}, "
                f"the signed manifest pins {pinned_sha}"
            )

    report["ok"] = True
    return report


def render_report(report: Mapping[str, Any]) -> str:
    """One line for a terminal: the verdict and, when broken, the reason."""

    if report.get("ok"):
        run_id = report.get("run_id") or "run"
        return f"OK: {run_id} verified ({len(report.get('artifacts') or [])} artifacts)"
    return f"FAILED: {report.get('reason')}"


__all__ = [
    "ARTIFACT_CANDIDATES",
    "MANIFEST_KIND",
    "MANIFEST_NAME",
    "MANIFEST_SCHEMA",
    "PRIMARY_ARTIFACT",
    "RECEIPT_NAME",
    "build_manifest",
    "load_private_key",
    "render_report",
    "verify_run",
    "write_manifest",
    "write_receipt",
]
