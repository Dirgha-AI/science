"""Signed research runs: the manifest pins the bytes, verify names what broke.

These drive the real CLI rather than the library helpers wherever the point is
the contract, because the contract is a command a second machine runs:
``dirgha-science verify <run-dir> --key-file <key>`` exits 0 on an intact run
and non-zero, with a named reason, on anything else.

Everything is offline. Live connectors are never called: the deferred run uses
``--max-results 0`` (no request is made), and the synthesised run injects a
``FakeConnector``.
"""

from __future__ import annotations

import json
from pathlib import Path

from dirgha_science import cli, signing
from dirgha_science.labs import research_cli, research_receipt
from dirgha_science.labs.deepresearch import FakeConnector, MultiConnector, SourceRecord

TEXT = (
    "Offline archives preserve source text exactly as retrieved, so a later "
    "quote can be checked verbatim against the archived bytes."
)
QUOTE = "Offline archives preserve source text exactly as retrieved"
SOURCE = SourceRecord(
    url="https://example.test/archive",
    title="Archive notes",
    text=TEXT,
    doi="https://doi.org/10.1234/ABC.5678",
    year="2024",
    authors=("Smith AB",),
)


def citing_synthesizer(prompt, records):
    record = records[0]
    return json.dumps(
        {
            "explanations": [
                {
                    "explanation_id": "exp-1",
                    "label": "Archived text can be re-checked",
                    "rationale": "The archived bytes are the bytes a quote is checked against.",
                }
            ],
            "evidence_items": [
                {
                    "evidence_id": "ev-1",
                    "explanation_id": "exp-1",
                    "stance": "supports",
                    "paper_id": record.paper_id,
                    "record_id": record.record_id,
                    "section": "abstract",
                    "quote": QUOTE,
                    "claim_supported": "The archive preserves wording.",
                }
            ],
            "cross_document_conflicts": [],
            "gaps": [],
        }
    )


def write_keypair(tmp_path: Path) -> tuple[Path, Path]:
    priv_pem, pub_pem = signing.generate_keypair()
    key = tmp_path / "key.bin"
    key.write_bytes(priv_pem)
    pub = tmp_path / "key.pub"
    pub.write_bytes(pub_pem)
    return key, pub


def signed_cli_run(tmp_path: Path, name: str = "run") -> tuple[Path, Path, Path]:
    """A deferred (offline) research run signed with a fresh key."""

    key, pub = write_keypair(tmp_path)
    out = tmp_path / name
    listed = [
        "research",
        "offline question",
        "--connector",
        "europepmc",
        "--max-results",
        "0",
        "--out",
        str(out),
        "--key-file",
        str(key),
    ]
    code = cli.main(listed)
    assert code == 2  # awaiting_synthesis is still a run worth signing
    return out, key, pub


# --------------------------------------------------------------------------
# Signing and the happy path
# --------------------------------------------------------------------------


def test_signed_run_writes_a_manifest_and_a_receipt_and_verifies(tmp_path, capsys) -> None:
    out, key, _ = signed_cli_run(tmp_path)
    capsys.readouterr()

    assert (out / "manifest.json").is_file()
    assert (out / "receipt.json").is_file()

    code = cli.main(["verify", str(out), "--key-file", str(key)])
    report = json.loads(capsys.readouterr().out)

    assert code == 0
    assert report["ok"] is True
    assert report["reason"] == research_receipt.REASON_OK
    assert [entry["file"] for entry in report["artifacts"]] == ["run.json", "prompt.md"]
    assert report["artifacts"][0]["sha256"] == research_receipt.sha256_hex(
        (out / "run.json").read_bytes()
    )


def test_the_manifest_pins_the_payload_file_by_its_own_bytes(tmp_path) -> None:
    out, _, _ = signed_cli_run(tmp_path)

    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    receipt = json.loads((out / "receipt.json").read_text(encoding="utf-8"))

    assert manifest["kind"] == research_receipt.MANIFEST_KIND
    assert manifest["schema"] == research_receipt.MANIFEST_SCHEMA
    assert manifest["primary"] == "run.json"
    assert manifest["status"] == "awaiting_synthesis"
    assert receipt["payload"]["payload_sha256"] == research_receipt.sha256_hex(
        research_receipt.canonical_json(manifest)
    )
    assert receipt["algorithm"] == "Ed25519"


def test_a_synthesised_run_pins_every_artifact_it_wrote(tmp_path) -> None:
    payload = research_cli.run_research(
        "q",
        connector=MultiConnector([("fake", FakeConnector({"q": [SOURCE]}))]),
        synthesizer=citing_synthesizer,
        out=tmp_path / "run",
    )
    assert payload["status"] == "synthesized"

    key = signing.load_private(signing.generate_keypair()[0])
    receipt = research_receipt.write_receipt(
        tmp_path / "run", key, status=payload["status"]
    )

    manifest = json.loads((tmp_path / "run" / "manifest.json").read_text(encoding="utf-8"))
    pinned = {entry["file"]: entry["sha256"] for entry in manifest["artifacts"]}
    assert set(pinned) == {
        "run.json",
        "prompt.md",
        "evidence-map.json",
        "verify-report.json",
    }
    for name, digest in pinned.items():
        assert digest == research_receipt.sha256_hex((tmp_path / "run" / name).read_bytes())

    report = research_receipt.verify_run(tmp_path / "run", private_key=key)
    assert report["ok"] is True
    assert len(report["artifacts"]) == 4
    assert receipt["payload"]["status"] == "synthesized"


def test_a_public_key_alone_is_enough_to_verify(tmp_path, capsys) -> None:
    out, _, pub = signed_cli_run(tmp_path)
    capsys.readouterr()

    assert cli.main(["verify", str(out), "--pub-key-file", str(pub)]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True


def test_a_bare_32_byte_key_file_is_accepted(tmp_path) -> None:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    key = Ed25519PrivateKey.generate()
    key_file = tmp_path / "raw.bin"
    key_file.write_bytes(key.private_bytes_raw())

    loaded = research_receipt.load_private_key(key_file)
    raw = key_file.read_bytes()
    dup = tmp_path / "dup.bin"
    dup.write_bytes(raw)

    assert loaded.public_key().public_bytes_raw() == key.public_key().public_bytes_raw()
    assert research_receipt.load_private_key(dup).sign(b"x") == key.sign(b"x")


# --------------------------------------------------------------------------
# Tamper: each failure has to say which thing broke
# --------------------------------------------------------------------------


def test_flipping_one_byte_in_the_run_payload_is_caught_and_named(tmp_path, capsys) -> None:
    out, key, _ = signed_cli_run(tmp_path)
    capsys.readouterr()
    pinned = json.loads((out / "manifest.json").read_text(encoding="utf-8"))["artifacts"]
    pinned_sha = next(e["sha256"] for e in pinned if e["file"] == "run.json")

    raw = bytearray((out / "run.json").read_bytes())
    raw[0] ^= 0x01  # one flipped byte, same length
    (out / "run.json").write_bytes(bytes(raw))

    code = cli.main(["verify", str(out), "--key-file", str(key)])
    report = json.loads(capsys.readouterr().out)

    assert code == 1
    assert report["ok"] is False
    assert report["reason"] == (
        f"sha256 mismatch: run.json hashes to {research_receipt.sha256_hex(bytes(raw))}, "
        f"the signed manifest pins {pinned_sha}"
    )


def test_a_reworded_manifest_does_not_pass_as_the_signed_one(tmp_path, capsys) -> None:
    out, key, _ = signed_cli_run(tmp_path)
    capsys.readouterr()
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    manifest["status"] = "synthesized"  # a claim the signature never covered
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")

    code = cli.main(["verify", str(out), "--key-file", str(key)])
    report = json.loads(capsys.readouterr().out)

    assert code == 1
    assert report["reason"].startswith("manifest mismatch: manifest.json is not the payload that was signed")


def test_a_missing_receipt_is_named_not_guessed(tmp_path, capsys) -> None:
    out, key, _ = signed_cli_run(tmp_path)
    capsys.readouterr()
    (out / "receipt.json").unlink()

    code = cli.main(["verify", str(out), "--key-file", str(key)])
    report = json.loads(capsys.readouterr().out)

    assert code == 1
    assert report["reason"] == research_receipt.REASON_NO_RECEIPT
    assert "missing receipt.json" in report["reason"]


def test_the_wrong_key_is_named(tmp_path, capsys) -> None:
    out, _, _ = signed_cli_run(tmp_path)
    other_key, _ = write_keypair(tmp_path)
    capsys.readouterr()

    code = cli.main(["verify", str(out), "--key-file", str(other_key)])
    report = json.loads(capsys.readouterr().out)

    assert code == 1
    assert report["reason"].startswith("wrong key: receipt signed by ed25519-")
    assert "but the verification key is ed25519-" in report["reason"]


def test_verifying_without_any_key_refuses_to_trust_the_embedded_one(tmp_path, capsys) -> None:
    out, _, _ = signed_cli_run(tmp_path)
    capsys.readouterr()

    code = cli.main(["verify", str(out)])
    report = json.loads(capsys.readouterr().out)

    assert code == 1
    assert report["reason"] == research_receipt.REASON_NO_KEY


def test_a_deleted_artifact_is_named(tmp_path, capsys) -> None:
    out, key, _ = signed_cli_run(tmp_path)
    capsys.readouterr()
    (out / "prompt.md").unlink()

    code = cli.main(["verify", str(out), "--key-file", str(key)])
    report = json.loads(capsys.readouterr().out)

    assert code == 1
    assert report["reason"] == "missing artifact: prompt.md is pinned by the manifest but absent"


def test_a_padded_artifact_is_named_as_a_size_mismatch(tmp_path, capsys) -> None:
    out, key, _ = signed_cli_run(tmp_path)
    capsys.readouterr()
    with open(out / "prompt.md", "ab") as handle:
        handle.write(b"\n")

    code = cli.main(["verify", str(out), "--key-file", str(key)])
    report = json.loads(capsys.readouterr().out)

    assert code == 1
    assert report["reason"].startswith("size mismatch: prompt.md is ")


# --------------------------------------------------------------------------
# An unsigned run is honest about being unsigned
# --------------------------------------------------------------------------


def test_an_unsigned_run_writes_a_manifest_but_no_receipt(tmp_path, capsys) -> None:
    out = tmp_path / "unsigned"
    code = cli.main(
        [
            "research",
            "offline question",
            "--connector",
            "europepmc",
            "--max-results",
            "0",
            "--out",
            str(out),
        ]
    )
    captured = capsys.readouterr()

    assert code == 2
    assert (out / "manifest.json").is_file()
    assert not (out / "receipt.json").exists()
    printed = json.loads(captured.out)
    assert printed["receipt"] is None
    assert "unsigned" in printed["manifest_note"]
    assert "UNSIGNED" in captured.err

    verify_code = cli.main(["verify", str(out)])
    report = json.loads(capsys.readouterr().out)
    assert verify_code == 1
    assert report["reason"] == research_receipt.REASON_NO_RECEIPT


def test_an_unreadable_key_file_exits_before_the_run_starts(tmp_path, capsys) -> None:
    code = cli.main(
        [
            "research",
            "q",
            "--connector",
            "arxiv",
            "--out",
            str(tmp_path / "run"),
            "--key-file",
            str(tmp_path / "absent.bin"),
        ]
    )

    assert code == research_cli.EXIT_INPUT == 1
    assert "cannot read" in capsys.readouterr().out
    assert not (tmp_path / "run").exists()


def test_a_verify_of_a_plain_envelope_run_is_untouched_by_the_dispatch(tmp_path) -> None:
    # A directory whose manifest is not a research manifest keeps going to the
    # envelope verifier, which reports the missing envelope files itself.
    (tmp_path / "manifest.json").write_text(json.dumps({"task_id": "t"}), encoding="utf-8")

    assert cli._is_research_run(tmp_path) is False
    assert cli._is_research_run(tmp_path / "nowhere") is False
