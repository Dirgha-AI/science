"""Pluggable external anchor proofs with offline verification.

Three provider shapes are supported over offline fixtures (no network):

- ``ots-style-v1``: hash-commitment anchor (nonce + commitment over bundle hash).
- ``transparency-log-style-v1``: Merkle inclusion proof in a fixture log.
- ``rfc3161-style-v1``: signed timestamp token (Ed25519 over the token body).

An anchor document binds a canonical bundle hash. ``verify_anchor`` recomputes
the hash from the bundle itself (or checks an expected hash) and fails closed on
absence, malformed proofs, unknown providers, missing keys, or any mismatch.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from .task import canonical_json, sha256_bytes

ANCHOR_FORMAT = "dirgha-anchor-v1"
HEX_LEN = 64


def bundle_hash(bundle) -> str:
    """Deterministic SHA-256 over a canonical JSON bundle."""
    return sha256_bytes(canonical_json(bundle))


def _is_hex64(value) -> bool:
    return (
        isinstance(value, str)
        and len(value) == HEX_LEN
        and all(ch in "0123456789abcdef" for ch in value)
    )


@dataclass
class AnchorVerifyReport:
    ok: bool
    errors: list[str] = field(default_factory=list)
    provider: str | None = None
    bundle_hash: str | None = None

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "errors": list(self.errors),
            "provider": self.provider,
            "bundle_hash": self.bundle_hash,
        }


# --- OTS-style hash commitment ------------------------------------------------

class OtsStyleProvider:
    provider_id = "ots-style-v1"
    scheme = "hash-commitment-v1"

    def create(self, bundle, nonce: str | None = None) -> dict:
        h = bundle_hash(bundle)
        if nonce is None:
            nonce = sha256_bytes(canonical_json({"provider": self.provider_id, "bundle_hash": h}))
        commitment = sha256_bytes(canonical_json({
            "provider": self.provider_id,
            "scheme": self.scheme,
            "bundle_hash": h,
            "nonce": nonce,
            "kind": "hash-commitment",
        }))
        return {
            "provider": self.provider_id,
            "scheme": self.scheme,
            "bundle_hash": h,
            "nonce": nonce,
            "commitment": commitment,
        }

    def verify(self, proof: dict, expected_hash: str) -> list[str]:
        errors: list[str] = []
        if proof.get("provider") != self.provider_id:
            errors.append("proof provider mismatch")
        if proof.get("scheme") != self.scheme:
            errors.append("proof scheme mismatch")
        if proof.get("bundle_hash") != expected_hash:
            errors.append("proof bundle_hash does not match expected bundle hash")
        nonce = proof.get("nonce")
        commitment = proof.get("commitment")
        if not isinstance(nonce, str) or not nonce:
            errors.append("proof nonce missing")
        if not _is_hex64(commitment):
            errors.append("proof commitment missing or malformed")
        if not errors:
            recomputed = sha256_bytes(canonical_json({
                "provider": self.provider_id,
                "scheme": self.scheme,
                "bundle_hash": expected_hash,
                "nonce": nonce,
                "kind": "hash-commitment",
            }))
            if recomputed != commitment:
                errors.append("proof commitment mismatch")
        return errors


# --- Transparency-log-style Merkle inclusion ----------------------------------

def _merkle_node(left: bytes, right: bytes) -> bytes:
    return hashlib.sha256(b"\x01" + left + right).digest()


def _largest_pow2_less(n: int) -> int:
    k = 1
    while k * 2 < n:
        k *= 2
    return k


def _merkle_root(leaves: list[bytes]) -> bytes:
    if not leaves:
        return hashlib.sha256(b"").digest()
    if len(leaves) == 1:
        return leaves[0]
    k = _largest_pow2_less(len(leaves))
    return _merkle_node(_merkle_root(leaves[:k]), _merkle_root(leaves[k:]))


def _inclusion_path(leaves: list[bytes], index: int) -> list[bytes]:
    if len(leaves) == 1:
        return []
    k = _largest_pow2_less(len(leaves))
    if index < k:
        return _inclusion_path(leaves[:k], index) + [_merkle_root(leaves[k:])]
    return _inclusion_path(leaves[k:], index - k) + [_merkle_root(leaves[:k])]


def _tree_head(root: bytes, size: int) -> bytes:
    """Bind tree size into the published root so tree_size tamper fails."""
    return hashlib.sha256(b"\x01root-v1:" + size.to_bytes(8, "big") + root).digest()


def _root_from_inclusion(leaf: bytes, index: int, size: int, path: list[bytes]) -> bytes | None:
    if size < 1 or index < 0 or index >= size:
        return None
    h = leaf
    idx = index
    n = size
    pos = 0
    while n > 1:
        if pos >= len(path):
            return None
        sibling = path[pos]
        pos += 1
        k = _largest_pow2_less(n)
        if idx < k:
            h = _merkle_node(h, sibling)
            n = k
        else:
            h = _merkle_node(sibling, h)
            idx -= k
            n -= k
    if pos != len(path):
        return None
    return h


def _leaf_hash(bundle_digest: str) -> bytes:
    return hashlib.sha256(b"\x00" + bundle_digest.encode("utf-8")).digest()


class TransparencyLogStyleProvider:
    provider_id = "transparency-log-style-v1"
    scheme = "merkle-inclusion-v1"

    def create(self, bundle, log_entries: list | None = None, index: int | None = None) -> dict:
        h = bundle_hash(bundle)
        if log_entries is None:
            log_entries = [h]
            index = 0
        if not isinstance(log_entries, list) or not log_entries:
            raise ValueError("log_entries must be a non-empty list")
        digests = [bundle_hash(e) if not isinstance(e, str) else e for e in log_entries]
        if index is None:
            index = 0
        if not isinstance(index, int) or index < 0 or index >= len(digests):
            raise ValueError("index out of range for log_entries")
        if digests[index] != h:
            raise ValueError("bundle hash is not present at the selected log index")
        leaves = [_leaf_hash(d) for d in digests]
        path = _inclusion_path(leaves, index)
        return {
            "provider": self.provider_id,
            "scheme": self.scheme,
            "bundle_hash": h,
            "leaf_hash": leaves[index].hex(),
            "log_index": index,
            "tree_size": len(leaves),
            "root_hash": _tree_head(_merkle_root(leaves), len(leaves)).hex(),
            "inclusion_path": [p.hex() for p in path],
        }

    def verify(self, proof: dict, expected_hash: str) -> list[str]:
        errors: list[str] = []
        if proof.get("provider") != self.provider_id:
            errors.append("proof provider mismatch")
        if proof.get("scheme") != self.scheme:
            errors.append("proof scheme mismatch")
        if proof.get("bundle_hash") != expected_hash:
            errors.append("proof bundle_hash does not match expected bundle hash")
        leaf_hex = proof.get("leaf_hash")
        root_hex = proof.get("root_hash")
        index = proof.get("log_index")
        size = proof.get("tree_size")
        path = proof.get("inclusion_path")
        if not _is_hex64(leaf_hex):
            errors.append("proof leaf_hash missing or malformed")
        if not _is_hex64(root_hex):
            errors.append("proof root_hash missing or malformed")
        if not isinstance(index, int) or isinstance(index, bool) or index < 0:
            errors.append("proof log_index missing or malformed")
        if not isinstance(size, int) or isinstance(size, bool) or size < 1:
            errors.append("proof tree_size missing or malformed")
        if not isinstance(path, list) or not all(_is_hex64(p) for p in path):
            errors.append("proof inclusion_path missing or malformed")
        if errors:
            return errors
        if index >= size:
            errors.append("proof log_index out of range")
            return errors
        if leaf_hex != _leaf_hash(expected_hash).hex():
            errors.append("proof leaf_hash does not bind bundle hash")
            return errors
        try:
            path_bytes = [bytes.fromhex(p) for p in path]
        except ValueError:
            errors.append("proof inclusion_path malformed hex")
            return errors
        root = _root_from_inclusion(bytes.fromhex(leaf_hex), index, size, path_bytes)
        if root is None:
            errors.append("proof inclusion_path does not match tree shape")
        elif _tree_head(root, size).hex() != root_hex:
            errors.append("proof Merkle root mismatch")
        return errors


# --- RFC3161-style signed timestamp token -------------------------------------

class Rfc3161StyleProvider:
    provider_id = "rfc3161-style-v1"
    scheme = "timestamp-token-v1"

    def create(self, bundle, private_key=None, gen_time: str = "2026-01-01T00:00:00Z",
               serial: str | None = None) -> dict:
        if private_key is None:
            raise ValueError("private_key required for rfc3161-style anchor")
        from . import signing

        h = bundle_hash(bundle)
        if serial is None:
            serial = sha256_bytes(canonical_json({
                "provider": self.provider_id,
                "bundle_hash": h,
                "gen_time": gen_time,
            }))[:16]
        tst_info = {
            "version": 1,
            "hash_algorithm": "sha256",
            "message_imprint": h,
            "gen_time": gen_time,
            "serial": serial,
        }
        signature = signing.sign(private_key, canonical_json(tst_info)).hex()
        return {
            "provider": self.provider_id,
            "scheme": self.scheme,
            "bundle_hash": h,
            "tst_info": tst_info,
            "signature": signature,
        }

    def verify(self, proof: dict, expected_hash: str, public_key=None) -> list[str]:
        errors: list[str] = []
        if proof.get("provider") != self.provider_id:
            errors.append("proof provider mismatch")
        if proof.get("scheme") != self.scheme:
            errors.append("proof scheme mismatch")
        if proof.get("bundle_hash") != expected_hash:
            errors.append("proof bundle_hash does not match expected bundle hash")
        tst_info = proof.get("tst_info")
        signature = proof.get("signature")
        if not isinstance(tst_info, dict):
            errors.append("proof tst_info missing")
        else:
            if tst_info.get("version") != 1:
                errors.append("tst_info version mismatch")
            if tst_info.get("hash_algorithm") != "sha256":
                errors.append("tst_info hash_algorithm must be sha256")
            if tst_info.get("message_imprint") != expected_hash:
                errors.append("tst_info message_imprint does not bind bundle hash")
            for field_name in ("gen_time", "serial"):
                if not isinstance(tst_info.get(field_name), str) or not tst_info.get(field_name):
                    errors.append(f"tst_info {field_name} missing")
        if not isinstance(signature, str) or not signature:
            errors.append("proof signature missing")
        if public_key is None:
            errors.append("public key required to verify timestamp token")
        if errors:
            return errors
        from . import signing

        if isinstance(public_key, (bytes, bytearray)):
            public_key = signing.load_public(bytes(public_key))
        try:
            sig_bytes = bytes.fromhex(signature)
        except ValueError:
            errors.append("proof signature malformed hex")
            return errors
        if not signing.verify(public_key, canonical_json(tst_info), sig_bytes):
            errors.append("timestamp token signature verification failed")
        return errors


PROVIDERS = {
    OtsStyleProvider.provider_id: OtsStyleProvider,
    TransparencyLogStyleProvider.provider_id: TransparencyLogStyleProvider,
    Rfc3161StyleProvider.provider_id: Rfc3161StyleProvider,
}

PROVIDER_ALIASES = {
    "ots": OtsStyleProvider.provider_id,
    "ots-style": OtsStyleProvider.provider_id,
    "transparency-log": TransparencyLogStyleProvider.provider_id,
    "rfc3161": Rfc3161StyleProvider.provider_id,
}


def resolve_provider(name: str):
    key = PROVIDER_ALIASES.get(name, name)
    cls = PROVIDERS.get(key)
    if cls is None:
        raise ValueError(f"unknown anchor provider: {name}")
    return cls()


def create_anchor(bundle, provider: str = "ots-style-v1", **kwargs) -> dict:
    """Create a portable anchor document binding ``bundle``'s hash."""
    prov = resolve_provider(provider)
    proof = prov.create(bundle, **kwargs)
    return {
        "format": ANCHOR_FORMAT,
        "provider": prov.provider_id,
        "bundle_hash": bundle_hash(bundle),
        "proof": proof,
    }


def verify_anchor(anchor, bundle=None, expected_hash: str | None = None,
                  public_key=None) -> AnchorVerifyReport:
    """Independently verify an anchor document against a bundle or hash.

    Fails closed: an absent/malformed document, unknown provider, missing key,
    or any hash/signature mismatch returns ``ok=False`` with reasons.
    """
    errors: list[str] = []
    if anchor is None:
        return AnchorVerifyReport(False, ["anchor document missing"])
    if not isinstance(anchor, dict):
        return AnchorVerifyReport(False, ["anchor document must be a JSON object"])
    provider_id = anchor.get("provider")
    doc_hash = anchor.get("bundle_hash")
    if anchor.get("format") != ANCHOR_FORMAT:
        errors.append(f"anchor format must be {ANCHOR_FORMAT}")
    if provider_id not in PROVIDERS:
        errors.append(f"unknown anchor provider: {provider_id!r}")
    if not _is_hex64(doc_hash):
        errors.append("anchor bundle_hash missing or malformed")
    proof = anchor.get("proof")
    if not isinstance(proof, dict):
        errors.append("anchor proof missing")

    bound_hash: str | None = None
    if bundle is not None:
        bound_hash = bundle_hash(bundle)
    if expected_hash is not None:
        if not _is_hex64(expected_hash):
            errors.append("expected_hash malformed")
        elif bound_hash is not None and expected_hash != bound_hash:
            errors.append("expected_hash does not match supplied bundle")
        else:
            bound_hash = expected_hash
    if bound_hash is None:
        errors.append("no bundle or expected_hash supplied for independent binding")
    elif _is_hex64(doc_hash) and bound_hash != doc_hash:
        errors.append("anchor bundle_hash does not match bundle hash")

    if errors:
        return AnchorVerifyReport(False, errors, provider_id, bound_hash or doc_hash)

    if proof.get("provider") != provider_id:
        errors.append("proof provider does not match anchor provider")
    if proof.get("bundle_hash") != bound_hash:
        errors.append("proof bundle_hash does not match bound hash")

    prov = PROVIDERS[provider_id]()
    if isinstance(prov, Rfc3161StyleProvider):
        errors.extend(prov.verify(proof, bound_hash, public_key=public_key))
    else:
        errors.extend(prov.verify(proof, bound_hash))
    return AnchorVerifyReport(not errors, errors, provider_id, bound_hash)


def write_anchor(path: str | Path, anchor: dict) -> Path:
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(anchor, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return dest


def verify_anchor_file(anchor_path: str | Path, bundle=None,
                       expected_hash: str | None = None,
                       public_key=None) -> AnchorVerifyReport:
    p = Path(anchor_path)
    if not p.is_file():
        return AnchorVerifyReport(False, [f"anchor file missing: {p.name}"])
    try:
        anchor = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return AnchorVerifyReport(False, [f"anchor file unreadable: {exc}"])
    return verify_anchor(anchor, bundle=bundle, expected_hash=expected_hash,
                         public_key=public_key)
