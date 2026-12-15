"""Receipt-format bridge between the labs and core receipt dialects.

Two signed-receipt shapes exist in this repo and must never be confused:

* labs -- ``dirgha_science.labs.receipts.sign_receipt``::

      {"payload": {..., "payload_sha256": <hex>, "algorithm": "Ed25519"},
       "signature": <base64>, "public_key": <base64 raw>,
       "algorithm": "Ed25519"}

  The signature is Ed25519 over the canonical JSON of the whole signed
  payload; the public key (raw 32 bytes, base64) is embedded in the
  receipt. Verified by ``labs.receipts.verify_receipt``.

* core -- ``dirgha_science.envelope.RunEnvelope.write_receipt`` with
  ``dirgha_science.signing``::

      {"task_id": ..., "manifest_sha256": ..., "head_hash": ...,
       "last_seq": ..., "scheme": "ed25519-v1" | "hmac-sha256-dev" |
       "unsigned-dev", "signature": <hex | None>, "issued_at": ...}

  The signature covers ``head_hash.encode("utf-8")`` only: Ed25519 via
  ``signing.sign`` (hex-encoded) for ``ed25519-v1``, or an HMAC-SHA256
  hex digest for ``hmac-sha256-dev``. Core receipts carry no key
  material, so the caller must supply the trust anchor -- the PEM
  public key (``core_public_pem``) or the HMAC key
  (``core_hmac_key``). Without it, verification fails closed; there is
  no embedded key to (mistakenly) trust.

Fail-closed throughout: unknown or ambiguous (both shapes at once)
formats, missing trust anchors, malformed fields and ``unsigned-dev``
receipts all return ``ok=False``. ``unsigned-dev`` is accepted only
when the caller explicitly passes ``allow_unsigned=True``.
``verify_any`` never raises on a malformed receipt.
"""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import Mapping
from typing import Any

__all__ = [
    "FORMAT_CONTEXTDESK",
    "FORMAT_CORE",
    "FORMAT_LABS",
    "FORMAT_UNKNOWN",
    "SCHEME_ED25519",
    "SCHEME_HMAC",
    "SCHEME_UNSIGNED",
    "detect_format",
    "verify_any",
]

FORMAT_LABS = "labs"
FORMAT_CORE = "core"
FORMAT_CONTEXTDESK = "contextdesk"
FORMAT_UNKNOWN = "unknown"

# Scheme names exactly as written by envelope.write_receipt.
SCHEME_ED25519 = "ed25519-v1"
SCHEME_HMAC = "hmac-sha256-dev"
SCHEME_UNSIGNED = "unsigned-dev"


def _result(ok: bool, fmt: str, reason: str) -> dict[str, Any]:
    return {"ok": bool(ok), "format": fmt, "reason": reason}


def detect_format(receipt: Any) -> str:
    """Classify ``receipt`` structurally as ``"labs"``, ``"core"`` or ``"unknown"``.

    Rules (keys only, never values beyond the shape of ``payload``):

    * labs: ``payload`` (a mapping), ``signature`` and ``public_key``
      are all present -- the outer shape ``labs.receipts.sign_receipt``
      produces.
    * core: ``scheme``, ``head_hash`` and ``signature`` are all
      present -- the shape ``envelope.write_receipt`` produces.
    * unknown: anything else, non-mapping receipts, and receipts that
      match both shapes at once (ambiguous -- never guess a verifier).
    """

    if not isinstance(receipt, Mapping):
        return FORMAT_UNKNOWN
    is_labs = (
        "payload" in receipt
        and "signature" in receipt
        and "public_key" in receipt
        and isinstance(receipt.get("payload"), Mapping)
    )
    is_core = (
        "scheme" in receipt and "head_hash" in receipt and "signature" in receipt
    )
    if is_labs and is_core:
        return FORMAT_UNKNOWN
    if is_labs:
        # ContextDesk dialect: same outer shape, no payload_sha256 binding;
        # its payload carries evidence_map_sha256 instead. The labs dialect
        # always carries payload_sha256, so that key disambiguates.
        payload = receipt.get("payload") or {}
        if "payload_sha256" not in payload and "evidence_map_sha256" in payload:
            return FORMAT_CONTEXTDESK
        return FORMAT_LABS
    if is_core:
        return FORMAT_CORE
    return FORMAT_UNKNOWN


def _as_hex_signature(signature: Any) -> str | None:
    """Normalise a hex signature (str, or ASCII bytes) to str; else None."""

    if isinstance(signature, str):
        return signature
    if isinstance(signature, (bytes, bytearray)):
        try:
            return bytes(signature).decode("ascii")
        except UnicodeDecodeError:
            return None
    return None


def _verify_labs(receipt: Mapping[str, Any], labs_public_key: Any) -> dict[str, Any]:
    from .receipts import verify_receipt

    try:
        ok = verify_receipt(receipt, public_key=labs_public_key)
    except (ImportError, RuntimeError):
        return _result(False, FORMAT_LABS, "cryptography_unavailable")
    except Exception:  # noqa: BLE001 - any defect is simply invalid
        return _result(False, FORMAT_LABS, "labs_verification_failed")
    return _result(ok, FORMAT_LABS, "ok" if ok else "labs_verification_failed")


def _verify_contextdesk(receipt: Mapping[str, Any]) -> dict[str, Any]:
    from .contextdesk.receipt import verify_receipt

    try:
        ok = verify_receipt(dict(receipt))
    except (ImportError, RuntimeError):
        return _result(False, FORMAT_CONTEXTDESK, "cryptography_unavailable")
    except Exception:  # noqa: BLE001 - any defect is simply invalid
        return _result(False, FORMAT_CONTEXTDESK, "contextdesk_verification_failed")
    return _result(ok, FORMAT_CONTEXTDESK, "ok" if ok else "contextdesk_verification_failed")


def _verify_core_ed25519(
    receipt: Mapping[str, Any], core_public_pem: Any
) -> dict[str, Any]:
    if core_public_pem is None:
        return _result(False, FORMAT_CORE, "core_public_key_missing")
    head_hash = receipt.get("head_hash")
    sig_hex = _as_hex_signature(receipt.get("signature"))
    if not isinstance(head_hash, str) or not head_hash or not sig_hex:
        return _result(False, FORMAT_CORE, "malformed_core_receipt")
    try:
        sig_bytes = bytes.fromhex(sig_hex)
    except ValueError:
        return _result(False, FORMAT_CORE, "core_signature_invalid")

    from .. import signing

    # signing.load_public(pem: bytes); accept str PEM for convenience and
    # pass through an already-loaded public-key object unchanged.
    if isinstance(core_public_pem, str):
        pem_bytes: bytes | None = core_public_pem.encode("utf-8")
    elif isinstance(core_public_pem, (bytes, bytearray)):
        pem_bytes = bytes(core_public_pem)
    else:
        pem_bytes = None
    try:
        public_key = signing.load_public(pem_bytes) if pem_bytes is not None else core_public_pem
        ok = signing.verify(public_key, head_hash.encode("utf-8"), sig_bytes)
    except (ImportError, RuntimeError):
        return _result(False, FORMAT_CORE, "cryptography_unavailable")
    except Exception:  # noqa: BLE001 - unreadable key / wrong key type: invalid
        return _result(False, FORMAT_CORE, "core_signature_invalid")
    return _result(ok, FORMAT_CORE, "ok" if ok else "core_signature_invalid")


def _verify_core_hmac(
    receipt: Mapping[str, Any], core_hmac_key: Any
) -> dict[str, Any]:
    if core_hmac_key is None:
        return _result(False, FORMAT_CORE, "core_hmac_key_missing")
    head_hash = receipt.get("head_hash")
    sig_hex = _as_hex_signature(receipt.get("signature"))
    if not isinstance(head_hash, str) or not head_hash or not sig_hex:
        return _result(False, FORMAT_CORE, "malformed_core_receipt")
    if isinstance(core_hmac_key, str):
        key_bytes = core_hmac_key.encode("utf-8")
    elif isinstance(core_hmac_key, (bytes, bytearray)):
        key_bytes = bytes(core_hmac_key)
    else:
        return _result(False, FORMAT_CORE, "malformed_core_receipt")
    # Mirrors envelope._sign: HMAC-SHA256 over head_hash, hex-encoded.
    expected = hmac.new(
        key_bytes, head_hash.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    try:
        ok = hmac.compare_digest(expected, sig_hex)
    except Exception:  # noqa: BLE001 - non-ASCII signature etc.: invalid
        return _result(False, FORMAT_CORE, "core_signature_invalid")
    return _result(ok, FORMAT_CORE, "ok" if ok else "core_signature_invalid")


def _verify_core(
    receipt: Mapping[str, Any],
    *,
    core_public_pem: Any,
    allow_unsigned: bool,
    core_hmac_key: Any,
) -> dict[str, Any]:
    scheme = receipt.get("scheme")

    if scheme == SCHEME_UNSIGNED:
        if not allow_unsigned:
            return _result(False, FORMAT_CORE, "unsigned_dev_not_trusted")
        head_hash = receipt.get("head_hash")
        signature = receipt.get("signature")
        # envelope._sign writes signature=None for unsigned receipts;
        # an absent/empty signature is the only consistent shape.
        if (
            not isinstance(head_hash, str)
            or not head_hash
            or not (signature is None or _as_hex_signature(signature) == "")
        ):
            return _result(False, FORMAT_CORE, "malformed_core_receipt")
        return _result(True, FORMAT_CORE, "unsigned_allowed")

    if scheme == SCHEME_ED25519:
        return _verify_core_ed25519(receipt, core_public_pem)

    if scheme == SCHEME_HMAC:
        return _verify_core_hmac(receipt, core_hmac_key)

    return _result(False, FORMAT_CORE, "unsupported_scheme")


def verify_any(
    receipt: Any,
    *,
    core_public_pem: Any = None,
    allow_unsigned: bool = False,
    core_hmac_key: Any = None,
    labs_public_key: Any = None,
) -> dict[str, Any]:
    """Verify a labs or core receipt, dispatching on its structure.

    Returns exactly ``{"ok": bool, "format": "labs"|"core"|"unknown",
    "reason": str}`` and never raises on malformed input.

    Parameters:
        core_public_pem: trust anchor for core ``ed25519-v1`` receipts --
            PEM bytes (as returned by ``signing.generate_keypair``), a
            PEM ``str``, or an already-loaded public-key object. Required
            for that scheme; labs receipts ignore it.
        allow_unsigned: must be explicitly ``True`` to accept a core
            ``unsigned-dev`` receipt (``ok=True``,
            ``reason="unsigned_allowed"``). Default ``False`` rejects it
            with ``reason="unsigned_dev_not_trusted"``. It never bypasses
            signature checks for signed schemes.
        core_hmac_key: trust anchor for core ``hmac-sha256-dev``
            receipts -- the symmetric key bytes (or str).
        labs_public_key: optional pinned key for labs receipts (raw
            32 bytes or a key object, as in
            ``labs.receipts.verify_receipt``). When ``None`` (default) the
            key embedded in the labs receipt is used, matching upstream
            labs behaviour -- pin a key when the caller has one.
    """

    fmt = detect_format(receipt)
    if fmt == FORMAT_UNKNOWN:
        return _result(False, FORMAT_UNKNOWN, "unknown_format")
    if fmt == FORMAT_CONTEXTDESK:
        return _verify_contextdesk(receipt)
    if fmt == FORMAT_LABS:
        return _verify_labs(receipt, labs_public_key)
    return _verify_core(
        receipt,
        core_public_pem=core_public_pem,
        allow_unsigned=allow_unsigned,
        core_hmac_key=core_hmac_key,
    )
