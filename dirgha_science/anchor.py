"""Offline anchor hooks for run bundles (RFC 3161-style and OTS-style fixtures).

The anchor layer binds a deterministic bundle hash to a proof document that can
be verified with no network access. Two proof shapes are implemented:

* ``rfc3161-fixture``: a timestamp-token-shaped proof carrying a message imprint
  over the bundle digest, TSA label, generation time and serial.
* ``ots-fixture``: an operations-chain proof (``sha256`` / ``append`` /
  ``prepend``) that derives a Merkle root from the bundle digest.

These fixtures are structural offline proofs, not cryptographic TSA or calendar
signatures. Every proof carries ``proof_sha256`` over its canonical body, and
optional HMAC-SHA256 signing (``hmac_key``) is supported. Absence, malformed
fields, a bundle-hash mismatch, a tampered body or a bad signature all fail
closed. A real external timestamp authority or calendar can implement the same
:class:`AnchorProvider` interface and plug into :func:`eln.export_eln`.
"""
from __future__ import annotations

import hashlib
import hmac
import re
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from .task import canonical_json, sha256_bytes

SCHEME_RFC3161 = "rfc3161-fixture"
SCHEME_OTS = "ots-fixture"

_HEX64_RE = re.compile(r"^[a-f0-9]{64}$")
_FIXTURE_GEN_TIME = "2026-01-01T00:00:00Z"
_OTS_DEFAULT_OPS = [
    {"op": "sha256"},
    {"op": "append", "value": "4f5453"},
    {"op": "sha256"},
]


def normalize_scheme(scheme: str) -> str:
    aliases = {
        "rfc3161": SCHEME_RFC3161,
        "rfc3161-fixture": SCHEME_RFC3161,
        "ots": SCHEME_OTS,
        "ots-fixture": SCHEME_OTS,
    }
    key = str(scheme or "").strip().lower()
    if key not in aliases:
        raise ValueError(f"unknown anchor scheme: {scheme!r}")
    return aliases[key]


def _require_hex64(value: Any, name: str) -> str:
    if not isinstance(value, str) or not _HEX64_RE.match(value):
        raise ValueError(f"{name} must be 64 lowercase hex characters")
    return value


def _proof_body(proof: dict) -> dict:
    return {k: v for k, v in proof.items() if k not in ("proof_sha256", "signature")}


def _proof_digest(proof: dict) -> str:
    return sha256_bytes(canonical_json(_proof_body(proof)))


def _finalize_proof(proof: dict, hmac_key: bytes | None) -> dict:
    proof["proof_sha256"] = _proof_digest(proof)
    if hmac_key:
        proof["signature"] = hmac.new(
            hmac_key, canonical_json(_proof_body(proof)), hashlib.sha256
        ).hexdigest()
    return proof


def _imprint(bundle_sha256: str) -> str:
    return sha256_bytes(bundle_sha256.encode("ascii"))


def _apply_ops(start_hex: str, ops: list[dict]) -> str:
    if not isinstance(ops, list) or not ops:
        raise ValueError("ots ops must be a non-empty list")
    data = bytes.fromhex(start_hex)
    for i, op in enumerate(ops):
        if not isinstance(op, dict):
            raise ValueError(f"ots ops[{i}] must be an object")
        kind = op.get("op")
        if kind == "sha256":
            data = hashlib.sha256(data).digest()
        elif kind in ("append", "prepend"):
            value = op.get("value")
            if not isinstance(value, str):
                raise ValueError(f"ots ops[{i}].value must be hex")
            try:
                extra = bytes.fromhex(value)
            except ValueError as exc:
                raise ValueError(f"ots ops[{i}].value is not valid hex") from exc
            data = data + extra if kind == "append" else extra + data
        else:
            raise ValueError(f"ots ops[{i}] unsupported op: {kind!r}")
    return data.hex()


@dataclass
class AnchorVerifyResult:
    ok: bool
    errors: list[str] = field(default_factory=list)
    scheme: str | None = None
    bundle_sha256: str | None = None
    verified_by: str = "none"  # none | fixture-integrity | hmac-verified

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "errors": list(self.errors),
            "scheme": self.scheme,
            "bundle_sha256": self.bundle_sha256,
            "verified_by": self.verified_by,
        }


def verify_anchor_proof(
    proof: dict | None,
    expected_bundle_sha256: str,
    *,
    hmac_key: bytes | None = None,
) -> AnchorVerifyResult:
    """Verify an offline anchor proof binds ``expected_bundle_sha256``.

    Fails closed when the proof is absent, malformed, has a mismatched bundle
    hash, has a tampered integrity digest or scheme body, or when HMAC signing
    was used and the key is missing or wrong.
    """
    errors: list[str] = []
    try:
        expected = _require_hex64(expected_bundle_sha256, "expected bundle_sha256")
    except ValueError as exc:
        return AnchorVerifyResult(False, [str(exc)])
    if proof is None:
        return AnchorVerifyResult(False, ["anchor proof absent"], bundle_sha256=expected)
    if not isinstance(proof, dict):
        return AnchorVerifyResult(False, ["anchor proof must be a JSON object"],
                                  bundle_sha256=expected)

    raw_scheme = proof.get("scheme")
    try:
        scheme = normalize_scheme(raw_scheme)
    except ValueError as exc:
        return AnchorVerifyResult(False, [str(exc)], scheme=str(raw_scheme),
                                  bundle_sha256=expected)

    stored_bundle = proof.get("bundle_sha256")
    if stored_bundle != expected:
        errors.append("anchor proof bundle_sha256 does not match expected bundle hash")

    stored_digest = proof.get("proof_sha256")
    try:
        computed_digest = _proof_digest(proof)
    except (TypeError, ValueError) as exc:
        computed_digest = ""
        errors.append(f"anchor proof body is not canonical JSON: {exc}")
    if stored_digest != computed_digest:
        errors.append("anchor proof_sha256 mismatch (tampered)")

    verified_by = "fixture-integrity"
    signature = proof.get("signature")
    if signature is not None or hmac_key is not None:
        if hmac_key is None:
            errors.append("anchor proof is signed but no hmac_key was supplied")
        elif signature is None:
            errors.append("anchor proof is missing signature for supplied hmac_key")
        else:
            expected_sig = hmac.new(
                hmac_key, canonical_json(_proof_body(proof)), hashlib.sha256
            ).hexdigest()
            if not isinstance(signature, str) or not hmac.compare_digest(expected_sig, signature):
                errors.append("anchor proof signature invalid")
            else:
                verified_by = "hmac-verified"

    if scheme == SCHEME_RFC3161:
        if proof.get("hash_algorithm") != "sha256":
            errors.append("rfc3161 proof hash_algorithm must be sha256")
        if proof.get("message_imprint") != _imprint(expected):
            errors.append("rfc3161 message_imprint does not bind the bundle hash")
        for field_name in ("tsa", "gen_time", "serial"):
            if not isinstance(proof.get(field_name), str) or not proof.get(field_name):
                errors.append(f"rfc3161 proof missing {field_name}")
    elif scheme == SCHEME_OTS:
        if proof.get("hash_algorithm") != "sha256":
            errors.append("ots proof hash_algorithm must be sha256")
        if proof.get("message_sha256") != _imprint(expected):
            errors.append("ots message_sha256 does not bind the bundle hash")
        ops = proof.get("ops")
        root = proof.get("merkle_root")
        try:
            computed_root = _apply_ops(_imprint(expected), ops) if isinstance(ops, list) else ""
        except (ValueError, TypeError) as exc:
            computed_root = ""
            errors.append(f"ots proof ops invalid: {exc}")
        if not isinstance(root, str) or root != computed_root:
            errors.append("ots merkle_root does not match recomputed ops chain")

    return AnchorVerifyResult(
        ok=not errors,
        errors=errors,
        scheme=scheme,
        bundle_sha256=expected,
        verified_by=verified_by if not errors else "none",
    )


def make_rfc3161_fixture(
    bundle_sha256: str,
    *,
    hmac_key: bytes | None = None,
    tsa: str = "offline-fixture-tsa",
    gen_time: str = _FIXTURE_GEN_TIME,
    serial: str = "0001",
    policy: str = "offline-fixture-policy",
) -> dict:
    """Build a deterministic RFC 3161-shaped offline fixture proof."""
    bundle = _require_hex64(bundle_sha256, "bundle_sha256")
    proof = {
        "scheme": SCHEME_RFC3161,
        "version": 1,
        "bundle_sha256": bundle,
        "hash_algorithm": "sha256",
        "message_imprint": _imprint(bundle),
        "tsa": tsa,
        "gen_time": gen_time,
        "serial": serial,
        "policy": policy,
        "fixture": True,
        "note": "offline structural fixture; not a cryptographic TSA signature",
    }
    return _finalize_proof(proof, hmac_key)


def make_ots_fixture(
    bundle_sha256: str,
    *,
    hmac_key: bytes | None = None,
    ops: list[dict] | None = None,
    calendar: str = "offline-fixture-calendar",
    anchor_label: str = "offline-fixture",
) -> dict:
    """Build a deterministic OTS-shaped offline fixture proof."""
    bundle = _require_hex64(bundle_sha256, "bundle_sha256")
    chosen_ops = [dict(op) for op in (ops if ops is not None else _OTS_DEFAULT_OPS)]
    start = _imprint(bundle)
    root = _apply_ops(start, chosen_ops)
    proof = {
        "scheme": SCHEME_OTS,
        "version": 1,
        "bundle_sha256": bundle,
        "hash_algorithm": "sha256",
        "message_sha256": start,
        "ops": chosen_ops,
        "merkle_root": root,
        "calendar": calendar,
        "anchor": {"kind": "fixture", "label": anchor_label},
        "fixture": True,
        "note": "offline structural fixture; not a calendar-attested timestamp",
    }
    return _finalize_proof(proof, hmac_key)


@runtime_checkable
class AnchorProvider(Protocol):
    """Hook interface for anchoring a bundle hash and verifying its proof."""

    scheme: str

    def create(self, bundle_sha256: str) -> dict: ...

    def verify(self, proof: dict | None, expected_bundle_sha256: str) -> AnchorVerifyResult: ...


class FixtureAnchorProvider:
    """Deterministic offline anchor provider for tests and dry runs."""

    def __init__(
        self,
        scheme: str = SCHEME_RFC3161,
        *,
        hmac_key: bytes | None = None,
        **kwargs: Any,
    ) -> None:
        self.scheme = normalize_scheme(scheme)
        self.hmac_key = hmac_key
        self.kwargs = dict(kwargs)

    def create(self, bundle_sha256: str) -> dict:
        if self.scheme == SCHEME_RFC3161:
            return make_rfc3161_fixture(bundle_sha256, hmac_key=self.hmac_key, **self.kwargs)
        return make_ots_fixture(bundle_sha256, hmac_key=self.hmac_key, **self.kwargs)

    def verify(self, proof: dict | None, expected_bundle_sha256: str) -> AnchorVerifyResult:
        return verify_anchor_proof(proof, expected_bundle_sha256, hmac_key=self.hmac_key)


def make_fixture_anchor(scheme: str = SCHEME_RFC3161, **kwargs: Any) -> FixtureAnchorProvider:
    """Factory for an offline fixture provider (``rfc3161`` or ``ots``)."""
    return FixtureAnchorProvider(scheme, **kwargs)
