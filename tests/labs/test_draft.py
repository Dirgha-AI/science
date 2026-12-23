"""A draft from a verified map cites every claim; anything else is refused."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dirgha_science.labs.contextdesk import draft as draft_module
from dirgha_science.labs.contextdesk.citations import load_corpus
from dirgha_science.labs.contextdesk.cli import main as cli_main
from dirgha_science.labs.contextdesk.draft import (
    DraftRefused,
    audit_draft,
    check_verified,
    draft_from_evidence_map,
    parse_draft,
    validate_draft,
)
from dirgha_science.labs.contextdesk.verify import verify_evidence_map

REPO_ROOT = Path(__file__).resolve().parent
EXAMPLE = REPO_ROOT / "fixtures" / "responses" / "evidence-map.example.json"
CORPUS = REPO_ROOT / "fixtures" / "corpus" / "synthetic-records.jsonl"


def load_example() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def records():
    return load_corpus(CORPUS)


def verified_example() -> tuple[dict, dict]:
    verified, report = verify_evidence_map(load_example(), records())
    assert report.passed
    return verified, report.to_dict()


def test_every_claim_sentence_in_a_draft_from_a_verified_map_is_cited() -> None:
    verified, report = verified_example()
    draft = draft_from_evidence_map(verified, report)

    assert draft.claims, "the draft has no claim sentences to check"
    assert audit_draft(draft.markdown, verified) == ()

    known = {item["evidence_id"] for item in verified["evidence_items"]}
    for sentence in draft.claims:
        assert sentence.citations, f"uncited claim sentence: {sentence.text!r}"
        assert set(sentence.citations) <= known

    # Every verified evidence item is reachable from the draft text.
    assert set(draft.cited_ids()) == known


def test_an_invented_citation_is_rejected_with_the_offending_span() -> None:
    verified, report = verified_example()
    draft = draft_from_evidence_map(verified, report)

    invented = "Vitamin D prevents diabetes in every population [ev-99]."
    tampered = f"{draft.markdown}\n{invented}\n"

    with pytest.raises(DraftRefused) as excinfo:
        validate_draft(tampered, verified)

    assert excinfo.value.code == draft_module.CODE_UNRESOLVED_CITATION
    assert "[ev-99]" in excinfo.value.reason
    assert excinfo.value.span == invented
    assert excinfo.value.evidence_id == "ev-99"


def test_an_uncited_claim_sentence_is_rejected_with_its_span() -> None:
    verified, _ = verified_example()
    uncited = "The patient clearly needs dialysis today."

    with pytest.raises(DraftRefused) as excinfo:
        validate_draft(f"# Draft\n\n{uncited}\n", verified)

    assert excinfo.value.code == draft_module.CODE_UNCITED_SENTENCE
    assert excinfo.value.span == uncited
    assert excinfo.value.reason == draft_module.UNCITED_SENTENCE.format(span=uncited)


def test_a_draft_from_an_unverified_map_is_refused() -> None:
    instance = load_example()
    instance["evidence_items"].append(dict(instance["evidence_items"][0]))
    _, failing = verify_evidence_map(instance, records())
    assert not failing.passed
    assert failing.unresolved_after >= 1

    with pytest.raises(DraftRefused) as excinfo:
        draft_from_evidence_map(instance, failing.to_dict())

    assert excinfo.value.code == draft_module.CODE_NOT_VERIFIED
    assert excinfo.value.reason == draft_module.NOT_VERIFIED_FAILED.format(
        unresolved=failing.unresolved_after
    )


def test_a_map_that_still_holds_a_dropped_item_is_refused() -> None:
    instance = load_example()
    instance["evidence_items"][0]["quote"] = "A quote that is nowhere in the corpus."
    verified, report = verify_evidence_map(instance, records())
    assert report.passed
    assert "ev-1" not in {item["evidence_id"] for item in verified["evidence_items"]}

    # The unverified input still carries ev-1; its verdict is `dropped`, so it
    # must not be drafted from.
    with pytest.raises(DraftRefused) as excinfo:
        draft_from_evidence_map(instance, report.to_dict())

    assert excinfo.value.code == draft_module.CODE_NOT_VERIFIED
    assert excinfo.value.reason == draft_module.NOT_VERIFIED_DROPPED.format(
        evidence_id="ev-1"
    )


def test_a_map_with_no_verify_report_is_refused() -> None:
    with pytest.raises(DraftRefused) as excinfo:
        draft_from_evidence_map(load_example(), None)

    assert excinfo.value.code == draft_module.CODE_NOT_VERIFIED
    assert excinfo.value.reason == draft_module.NOT_VERIFIED_NO_REPORT


def test_an_item_appended_after_verification_is_refused() -> None:
    verified, report = verified_example()
    extended = json.loads(json.dumps(verified))
    extra = dict(extended["evidence_items"][0])
    extra.update(evidence_id="ev-late", quote="A claim added after the verifier ran.")
    extended["evidence_items"].append(extra)

    with pytest.raises(DraftRefused) as excinfo:
        check_verified(extended, report)

    assert excinfo.value.code == draft_module.CODE_NOT_VERIFIED
    assert excinfo.value.reason == draft_module.NOT_VERIFIED_MISSING_VERDICT.format(
        evidence_id="ev-late"
    )


def test_an_explanation_with_no_verified_item_cannot_be_drafted() -> None:
    verified, report = verified_example()
    orphan = json.loads(json.dumps(verified))
    orphan["explanations"].append(
        {
            "explanation_id": "exp-orphan",
            "label": "An uncited theory",
            "rationale": "No record in the map supports this.",
            "confidence": "low",
            "evidence_quality": "insufficient",
        }
    )

    with pytest.raises(DraftRefused) as excinfo:
        draft_from_evidence_map(orphan, report)

    assert excinfo.value.code == draft_module.CODE_UNCITABLE_EXPLANATION
    assert excinfo.value.reason == draft_module.UNCITABLE_EXPLANATION.format(
        explanation_id="exp-orphan"
    )


def test_gaps_are_recorded_as_excluded_rather_than_drafted_uncited() -> None:
    verified, report = verified_example()
    draft = draft_from_evidence_map(verified, report)

    excluded_gaps = [entry for entry in draft.excluded if entry["kind"] == "gap"]
    assert {entry["id"] for entry in excluded_gaps} == {
        gap["gap_id"] for gap in verified["gaps"]
    }
    for entry in excluded_gaps:
        assert entry["reason"].strip()

    drafted = " ".join(sentence.text for sentence in draft.claims)
    assert "No repeat creatinine or eGFR" not in drafted


def test_a_quoted_full_stop_does_not_split_a_cited_sentence() -> None:
    sentences = parse_draft('- A claim [ev-1] (rct, supports: "It works. It is short.")\n')
    assert len(sentences) == 1
    assert sentences[0].citations == ("ev-1",)


def test_cli_draft_writes_a_cited_draft_and_refuses_an_unverified_map(tmp_path: Path) -> None:
    verified, report = verified_example()
    map_path = tmp_path / "map.json"
    report_path = tmp_path / "report.json"
    out_path = tmp_path / "draft.md"
    map_path.write_text(json.dumps(verified), encoding="utf-8")
    report_path.write_text(json.dumps(report), encoding="utf-8")

    assert cli_main(
        [
            "draft",
            "--map",
            str(map_path),
            "--report",
            str(report_path),
            "--out",
            str(out_path),
        ]
    ) == 0
    written = out_path.read_text(encoding="utf-8")
    assert "[ev-" in written
    assert audit_draft(written, verified) == ()

    bad_path = tmp_path / "bad-report.json"
    bad_path.write_text(
        json.dumps({"passed": False, "unresolved_after": 2, "verdicts": []}), encoding="utf-8"
    )
    assert cli_main(
        [
            "draft",
            "--map",
            str(map_path),
            "--report",
            str(bad_path),
            "--out",
            str(tmp_path / "refused.md"),
        ]
    ) == 1
    assert not (tmp_path / "refused.md").exists()
