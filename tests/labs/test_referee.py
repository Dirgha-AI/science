"""Referee mode (SCI-08): the strongest falsification attempt per claim.

What is pinned here:

* a claim whose records both support and contradict it is ``weakened``, and one
  whose records only contradict it is ``falsified``;
* a claim with only supporting records ``survived`` the attempt, and the reason
  says survival is not verification;
* a claim with no record in the map is ``untestable`` with no attempt at all,
  and a claim whose records are all ``unclear`` is ``untestable`` but grounded;
* a documented cross-document conflict weakens a claim that its own records
  otherwise only support;
* a falsification attempt with no citation is refused, and so is one citing an
  evidence id the map does not hold;
* the run output carries the referee block, one verdict per claim, and the
  block validates against its schema.

Everything is offline: maps are built in memory, and the integration test uses
``FakeConnector`` plus an injected synthesizer.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from dirgha_science.labs import research_cli
from dirgha_science.labs.deepresearch import FakeConnector, MultiConnector, SourceRecord
from dirgha_science.labs.referee import (
    OUTCOMES,
    FalsificationAttempt,
    UncitedAttemptError,
    UnresolvableCitationError,
    outcome_vocabulary,
    referee_evidence_map,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA = REPO_ROOT / "dirgha_science" / "schema" / "referee.schema.json"


def item(evidence_id, claim_id, stance, quote="a verbatim span"):
    return {
        "evidence_id": evidence_id,
        "explanation_id": claim_id,
        "stance": stance,
        "paper_id": f"PAPER-{evidence_id}",
        "record_id": f"rec-{evidence_id}",
        "section": "results",
        "quote": quote,
        "claim_supported": "a synthetic claim",
    }


def evidence_map(*, explanations, items=(), conflicts=()):
    return {
        "explanations": [
            {"explanation_id": claim_id, "label": label, "rationale": rationale}
            for claim_id, label, rationale in explanations
        ],
        "evidence_items": list(items),
        "cross_document_conflicts": list(conflicts),
        "gaps": [],
    }


# --------------------------------------------------------------------------
# Outcomes: what the map's own evidence does to the claim
# --------------------------------------------------------------------------


def test_supporting_only_claim_survives_and_is_not_called_verified() -> None:
    report = referee_evidence_map(
        evidence_map(
            explanations=[("exp-1", "Renal values cannot both be right", "eGFR derives from creatinine")],
            items=[item("ev-1", "exp-1", "supports")],
        )
    )

    (verdict,) = report.claims
    assert verdict.outcome == "survived"
    assert verdict.attempt is not None
    assert verdict.attempt.cites == ("ev-1",)
    assert verdict.attempt.kind == "support_only"
    assert "not verification" in verdict.reason
    assert "verification" in verdict.attempt.test or "none does" in verdict.attempt.test


def test_supporting_and_contradicting_records_weaken_the_claim() -> None:
    report = referee_evidence_map(
        evidence_map(
            explanations=[("exp-1", "Intensive control lowers cardiovascular risk", "trials disagree")],
            items=[
                item("ev-1", "exp-1", "supports"),
                item("ev-2", "exp-1", "contradicts"),
                item("ev-3", "exp-1", "unclear"),
            ],
        )
    )

    (verdict,) = report.claims
    assert verdict.outcome == "weakened"
    assert verdict.attempt is not None
    assert set(verdict.attempt.cites) == {"ev-1", "ev-2"}
    assert verdict.attempt.kind == "contradiction"
    assert "ev-2" in verdict.reason and "ev-1" in verdict.reason


def test_only_contradicting_records_falsify_the_claim() -> None:
    report = referee_evidence_map(
        evidence_map(
            explanations=[("exp-1", "Vitamin D lowers HbA1c by 1%", "a single small trial")],
            items=[item("ev-1", "exp-1", "contradicts")],
        )
    )

    (verdict,) = report.claims
    assert verdict.outcome == "falsified"
    assert verdict.attempt is not None
    assert verdict.attempt.cites == ("ev-1",)
    assert "no record in this map supports it" in verdict.reason


def test_claim_with_no_record_is_untestable_and_records_the_absence() -> None:
    report = referee_evidence_map(
        evidence_map(
            explanations=[("exp-1", "A claim nothing in the map touches", "no support was retrieved")],
        )
    )

    (verdict,) = report.claims
    assert verdict.outcome == "untestable"
    assert verdict.attempt is None
    assert verdict.grounded is False
    assert "no record" in verdict.reason
    assert verdict.to_dict()["attempt"] is None


def test_unclear_records_leave_the_claim_untestable_but_grounded() -> None:
    report = referee_evidence_map(
        evidence_map(
            explanations=[("exp-1", "An inconclusive question", "the map hedges")],
            items=[item("ev-1", "exp-1", "unclear"), item("ev-2", "exp-1", "unclear")],
        )
    )

    (verdict,) = report.claims
    assert verdict.outcome == "untestable"
    assert verdict.attempt is not None
    assert verdict.attempt.cites == ("ev-1", "ev-2")
    assert verdict.attempt.kind == "indeterminate"
    assert "determinate stance" in verdict.reason


def test_cross_document_conflict_weakens_an_otherwise_supported_claim() -> None:
    report = referee_evidence_map(
        evidence_map(
            explanations=[("exp-1", "Vitamin D modestly lowers HbA1c", "one small trial")],
            items=[item("ev-1", "exp-1", "supports"), item("ev-2", "exp-2", "unclear")],
            conflicts=[
                {
                    "conflict_id": "conf-1",
                    "topic": "Vitamin D and HbA1c",
                    "side_a": ["ev-1"],
                    "side_b": ["ev-2"],
                    "why_it_matters": "The records disagree, so the question is uncertain.",
                }
            ],
        )
    )

    verdict = report.outcome_for("exp-1")
    assert verdict.outcome == "weakened"
    assert verdict.attempt is not None
    assert set(verdict.attempt.cites) == {"ev-1", "ev-2"}
    assert verdict.attempt.kind == "conflict"
    assert "conf-1" in verdict.reason


def test_records_belonging_to_other_claims_are_never_cited() -> None:
    report = referee_evidence_map(
        evidence_map(
            explanations=[
                ("exp-1", "Claim one", "supported"),
                ("exp-2", "Claim two", "nothing in the map"),
            ],
            items=[
                item("ev-1", "exp-1", "supports"),
                item("ev-9", "exp-2", "contradicts"),
            ],
        )
    )

    assert report.outcome_for("exp-1").attempt.cites == ("ev-1",)
    falsified = report.outcome_for("exp-2")
    assert falsified.outcome == "falsified"
    assert falsified.attempt.cites == ("ev-9",)


# --------------------------------------------------------------------------
# Grounding: an uncited attempt is not an attempt
# --------------------------------------------------------------------------


def test_attempt_without_a_citation_is_rejected_at_construction() -> None:
    with pytest.raises(UncitedAttemptError, match="cites no evidence"):
        FalsificationAttempt(
            claim_id="exp-1", test="what would make it wrong", cites=(), kind="support_only"
        )


def test_attacker_returning_an_uncited_attempt_is_rejected() -> None:
    def attacker(claim, items):
        return {"test": "the claim is wrong if the trial was underpowered"}

    with pytest.raises(UncitedAttemptError, match="cites no evidence"):
        referee_evidence_map(
            evidence_map(
                explanations=[("exp-1", "A supported claim", "one record")],
                items=[item("ev-1", "exp-1", "supports")],
            ),
            attacker=attacker,
        )


def test_attacker_citing_evidence_absent_from_the_map_is_rejected() -> None:
    def attacker(claim, items):
        return {
            "test": "the claim is wrong if the larger trial found no effect",
            "cites": ["ev-404"],
        }

    with pytest.raises(UnresolvableCitationError, match="ev-404"):
        referee_evidence_map(
            evidence_map(
                explanations=[("exp-1", "A supported claim", "one record")],
                items=[item("ev-1", "exp-1", "supports")],
            ),
            attacker=attacker,
        )


def test_attacker_sharpens_the_attempt_but_does_not_set_the_outcome() -> None:
    def attacker(claim, items):
        assert claim.claim_id == "exp-1"
        assert [entry["evidence_id"] for entry in items] == ["ev-1", "ev-2"]
        return {
            "test": (
                "the claim is wrong if the supporting trial was underpowered: the "
                "larger trial found no difference between arms"
            ),
            "cites": ["ev-1", "ev-2"],
            "kind": "contradiction",
        }

    report = referee_evidence_map(
        evidence_map(
            explanations=[("exp-1", "Vitamin D lowers HbA1c", "two trials disagree")],
            items=[item("ev-1", "exp-1", "supports"), item("ev-2", "exp-1", "contradicts")],
        ),
        attacker=attacker,
    )

    (verdict,) = report.claims
    assert verdict.attempt.test.startswith("the claim is wrong if the supporting trial")
    assert verdict.attempt.cites == ("ev-1", "ev-2")
    assert verdict.outcome == "weakened"


def test_attacker_is_not_called_for_a_claim_with_no_record() -> None:
    calls: list[str] = []

    def attacker(claim, items):  # pragma: no cover - must not run
        calls.append(claim.claim_id)
        return {"test": "unreached", "cites": ["ev-1"]}

    report = referee_evidence_map(
        evidence_map(explanations=[("exp-1", "A claim with no record", "none retrieved")]),
        attacker=attacker,
    )

    assert calls == []
    assert report.outcome_for("exp-1").outcome == "untestable"


# --------------------------------------------------------------------------
# The recorded block
# --------------------------------------------------------------------------


def test_report_summary_counts_every_outcome_and_names_the_vocabulary() -> None:
    report = referee_evidence_map(
        evidence_map(
            explanations=[
                ("exp-1", "Contradicted", "a"),
                ("exp-2", "Supported", "b"),
                ("exp-3", "Unrecorded", "c"),
            ],
            items=[
                item("ev-1", "exp-1", "contradicts"),
                item("ev-2", "exp-2", "supports"),
            ],
        )
    )

    block = report.to_dict()
    assert block["summary"] == {
        "falsified": 1,
        "weakened": 0,
        "survived": 1,
        "untestable": 1,
        "claims": 3,
    }
    assert set(block["outcomes"]) == set(OUTCOMES)
    assert outcome_vocabulary()["untestable"].startswith("the map holds no record")


def test_referee_block_validates_against_its_schema() -> None:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)

    block = referee_evidence_map(
        evidence_map(
            explanations=[
                ("exp-1", "Contradicted", "a"),
                ("exp-2", "Supported", "b"),
                ("exp-3", "Unrecorded", "c"),
            ],
            items=[
                item("ev-1", "exp-1", "contradicts"),
                item("ev-2", "exp-2", "supports"),
            ],
        )
    ).to_dict()

    assert list(validator.iter_errors(block)) == []


def test_block_without_a_grounded_attempt_cannot_claim_a_pass() -> None:
    with pytest.raises(ValueError, match="only 'untestable' may be recorded"):
        from dirgha_science.labs.referee import Claim, RefereeVerdict

        RefereeVerdict(
            claim=Claim(claim_id="exp-1", label="A claim"),
            outcome="survived",
            reason="nothing was tried",
            attempt=None,
        )


# --------------------------------------------------------------------------
# Run output: the referee block lands in run.json, per claim
# --------------------------------------------------------------------------

TEXT_PLAIN = (
    "Archived text is re-checked verbatim, so a claim can be traced to its source."
)
QUOTE_PLAIN = "Archived text is re-checked verbatim"


def two_claim_synthesizer(prompt, records):
    first = records[0]
    return {
        "explanations": [
            {
                "explanation_id": "exp-1",
                "label": "A cited claim",
                "rationale": "Quoted from the retrieved abstract.",
            },
            {
                "explanation_id": "exp-2",
                "label": "An uncited claim",
                "rationale": "No retrieved record speaks to it.",
            },
        ],
        "evidence_items": [
            {
                "evidence_id": "ev-1",
                "explanation_id": "exp-1",
                "stance": "supports",
                "paper_id": first.paper_id,
                "record_id": first.record_id,
                "section": "abstract",
                "quote": QUOTE_PLAIN,
                "claim_supported": "the claim",
            }
        ],
        "cross_document_conflicts": [],
        "gaps": [],
    }


def test_run_output_carries_a_referee_block_per_claim(tmp_path) -> None:
    source = SourceRecord(
        url="https://example.test/plain",
        title="Plain paper",
        text=TEXT_PLAIN,
        doi="https://doi.org/10.1234/plain.1",
        year="2021",
    )
    multi = MultiConnector([("openalex", FakeConnector({"q": [source]}))])

    payload = research_cli.run_research(
        "q", connector=multi, synthesizer=two_claim_synthesizer, out=tmp_path
    )

    referee = payload["referee"]
    assert referee["summary"] == {
        "falsified": 0,
        "weakened": 0,
        "survived": 1,
        "untestable": 1,
        "claims": 2,
    }
    by_claim = {entry["claim_id"]: entry for entry in referee["claims"]}
    assert by_claim["exp-1"]["outcome"] == "survived"
    assert by_claim["exp-1"]["attempt"]["cites"] == ["ev-1"]
    assert by_claim["exp-2"]["outcome"] == "untestable"
    assert by_claim["exp-2"]["attempt"] is None

    run = json.loads((tmp_path / "run.json").read_text(encoding="utf-8"))
    assert run["referee"]["claims"] == referee["claims"]

    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    assert list(Draft202012Validator(schema).iter_errors(run["referee"])) == []


def test_deferred_run_has_no_referee_block(tmp_path) -> None:
    source = SourceRecord(
        url="https://example.test/plain",
        title="Plain paper",
        text=TEXT_PLAIN,
        doi="https://doi.org/10.1234/plain.1",
        year="2021",
    )
    multi = MultiConnector([("openalex", FakeConnector({"q": [source]}))])

    payload = research_cli.run_research("q", connector=multi, out=tmp_path)

    assert payload["status"] == "awaiting_synthesis"
    assert payload["referee"] is None


# --------------------------------------------------------------------------
# The register's acceptance shape: seeded broken claims vs sound claims
# --------------------------------------------------------------------------


def test_ten_seeded_broken_claims_are_flagged_and_ten_sound_ones_are_not() -> None:
    explanations = []
    items = []
    for index in range(10):
        broken_id = f"broken-{index}"
        sound_id = f"sound-{index}"
        explanations.append((broken_id, f"Seeded broken claim {index}", "deliberate flaw"))
        explanations.append((sound_id, f"Seeded sound claim {index}", "one supporting record"))
        items.append(item(f"evb-{index}", broken_id, "contradicts"))
        items.append(item(f"evs-{index}", sound_id, "supports"))

    report = referee_evidence_map(evidence_map(explanations=explanations, items=items))

    outcomes = {verdict.claim.claim_id: verdict.outcome for verdict in report.claims}
    broken = [outcomes[f"broken-{index}"] for index in range(10)]
    sound = [outcomes[f"sound-{index}"] for index in range(10)]

    assert broken == ["falsified"] * 10
    assert sound == ["survived"] * 10
    assert report.summary == {
        "falsified": 10,
        "weakened": 0,
        "survived": 10,
        "untestable": 0,
        "claims": 20,
    }
