"""Retraction and correction awareness at citation ingest (SCI-02).

The citation contract proves a quote is verbatim; it cannot see that the paper
was retracted. These tests pin the ingest-side behaviour that closes the gap:

* a retracted DOI is dropped from the corpus *and* recorded in the run's
  ``collection.excluded`` list with its DOI and the exact reason;
* a correction notice is recorded and flagged, never dropped;
* an ordinary paper is untouched;
* a malformed or missing retraction flag does not crash the ingest, and never
  hides a retraction that is actually stated.

Everything is offline: the connectors are exercised through a patched
``urlopen``, the loop through ``FakeConnector``.
"""

from __future__ import annotations

import json

from dirgha_science.labs import research_cli
from dirgha_science.labs.connectors import (
    EuropePMCConnector,
    OpenAlexConnector,
    flag_value,
)
from dirgha_science.labs.deepresearch import (
    FakeConnector,
    MultiConnector,
    SourceRecord,
    paper_id_for_url,
)
from dirgha_science.labs.retractions import exclusion_reason, partition_sources

TEXT_RETRACTED = (
    "The 1998 paper reported a link that the journal later withdrew as unsupported."
)
TEXT_CORRECTED = (
    "An erratum corrected two table entries but left the abstract conclusions unchanged."
)
TEXT_PLAIN = (
    "Archived text is re-checked verbatim, so a claim can be traced to its source."
)
TEXT_PARATEXT = "Table of contents for volume 12, issue 3."

RETRACTED_DOI = "https://doi.org/10.1234/retracted.1"
CORRECTED_DOI = "https://doi.org/10.1234/corrected.1"
PLAIN_DOI = "https://doi.org/10.1234/plain.1"


class FakeResponse:
    """Minimal ``urlopen`` response: status + read()/close()/getcode()."""

    def __init__(self, body: bytes, status: int = 200) -> None:
        self._body = body
        self.status = status
        self.code = status

    def read(self) -> bytes:
        return self._body

    def getcode(self) -> int:
        return self.status

    def close(self) -> None:
        pass


def install_fake_urlopen(monkeypatch, body) -> None:
    raw = body.encode("utf-8") if isinstance(body, str) else body

    def fake_urlopen(request, timeout=None):
        return FakeResponse(raw)

    monkeypatch.setattr("dirgha_science.labs.connectors.urlopen", fake_urlopen)


def _work(**overrides):
    work = {
        "id": "https://openalex.org/W1",
        "doi": PLAIN_DOI,
        "display_name": "A plain work",
        "publication_year": 2021,
        "type": "article",
        "is_retracted": False,
        "is_paratext": False,
        "primary_location": {"landing_page_url": "https://example.test/plain"},
        "abstract_inverted_index": {"Plain": [0], "abstract.": [1]},
    }
    work.update(overrides)
    return work


def openalex_body(*works) -> str:
    return json.dumps({"results": list(works)})


RETRACTED_SOURCE = SourceRecord(
    url="https://example.test/retracted",
    title="Withdrawn claim",
    text=TEXT_RETRACTED,
    doi=RETRACTED_DOI,
    year="1998",
    retracted=True,
    retracted_evidence=f"openalex:is_retracted=true doi={RETRACTED_DOI}",
)
CORRECTED_SOURCE = SourceRecord(
    url="https://example.test/corrected",
    title="Corrected paper",
    text=TEXT_CORRECTED,
    doi=CORRECTED_DOI,
    year="2020",
    correction="openalex:type=erratum",
)
PLAIN_SOURCE = SourceRecord(
    url="https://example.test/plain",
    title="Plain paper",
    text=TEXT_PLAIN,
    doi=PLAIN_DOI,
    year="2021",
)


def citing_synthesizer(paper_id, record_id, quote):
    def synthesize(prompt, records):
        return {
            "explanations": [
                {
                    "explanation_id": "exp-1",
                    "label": "Cited",
                    "rationale": "Quoted from the retrieved abstract.",
                }
            ],
            "evidence_items": [
                {
                    "evidence_id": "ev-1",
                    "explanation_id": "exp-1",
                    "stance": "supports",
                    "paper_id": paper_id,
                    "record_id": record_id,
                    "section": "abstract",
                    "quote": quote,
                    "claim_supported": "the claim",
                }
            ],
            "cross_document_conflicts": [],
            "gaps": [],
        }

    return synthesize


# --------------------------------------------------------------------------
# Flag parsing: fail open on the metadata, never on a stated retraction
# --------------------------------------------------------------------------


def test_flag_value_honours_real_spellings_and_shrugs_at_the_rest() -> None:
    assert flag_value(True) is True
    assert flag_value(False) is False
    assert flag_value("Y") is True
    assert flag_value("true") is True
    assert flag_value(1) is True
    assert flag_value(0) is False
    assert flag_value("maybe") is None
    assert flag_value(None) is None
    assert flag_value({"unexpected": "shape"}) is None
    assert flag_value(7) is None


def test_openalex_connector_records_retraction_and_correction(monkeypatch) -> None:
    install_fake_urlopen(
        monkeypatch,
        openalex_body(
            _work(
                doi=RETRACTED_DOI,
                display_name="Withdrawn claim",
                is_retracted=True,
                abstract_inverted_index={"Withdrawn": [0], "claim.": [1]},
            ),
            _work(),
            _work(
                id="https://openalex.org/W3",
                doi=CORRECTED_DOI,
                display_name="Erratum to a paper",
                type="erratum",
                abstract_inverted_index={"Erratum": [0], "text.": [1]},
            ),
        ),
    )

    records = OpenAlexConnector().search("anything", max_results=5)

    assert [record.doi for record in records] == [RETRACTED_DOI, PLAIN_DOI, CORRECTED_DOI]
    retracted, plain, erratum = records
    assert retracted.retracted is True
    assert retracted.retracted_evidence == f"openalex:is_retracted=true doi={RETRACTED_DOI}"
    assert plain.retracted is False and plain.retracted_evidence == ""
    assert plain.correction == "" and plain.paratext is False
    assert erratum.correction == "openalex:type=erratum"


def test_openalex_malformed_retraction_field_fails_open(monkeypatch) -> None:
    install_fake_urlopen(
        monkeypatch,
        openalex_body(
            _work(is_retracted="maybe"),
            _work(id="https://openalex.org/W2", doi="https://doi.org/10.1234/two.1", is_retracted={"weird": 1}),
            _work(id="https://openalex.org/W3", doi="https://doi.org/10.1234/three.1", is_retracted=7),
        ),
    )

    records = OpenAlexConnector().search("anything", max_results=5)

    # No crash, and no invented retraction: an unreadable field says nothing.
    assert len(records) == 3
    assert all(record.retracted is False for record in records)
    assert all(record.retracted_evidence == "" for record in records)


def test_openalex_missing_retraction_field_reads_as_no_claim(monkeypatch) -> None:
    work = _work()
    del work["is_retracted"]
    del work["is_paratext"]
    install_fake_urlopen(monkeypatch, openalex_body(work))

    (record,) = OpenAlexConnector().search("anything", max_results=5)

    assert record.retracted is False
    assert record.paratext is False


def test_openalex_stated_retraction_is_never_softened_by_a_string_flag(monkeypatch) -> None:
    install_fake_urlopen(monkeypatch, openalex_body(_work(is_retracted="Y")))

    (record,) = OpenAlexConnector().search("anything", max_results=5)

    assert record.retracted is True


def test_europepmc_connector_records_retraction_and_correction(monkeypatch) -> None:
    install_fake_urlopen(
        monkeypatch,
        json.dumps(
            {
                "resultList": {
                    "result": [
                        {
                            "id": "111",
                            "source": "MED",
                            "title": "Withdrawn claim",
                            "abstractText": TEXT_RETRACTED,
                            "doi": RETRACTED_DOI,
                            "pubYear": "1998",
                            "pubTypeList": {"pubType": ["Retracted Publication", "Journal Article"]},
                            "commentCorrectionList": {
                                "commentCorrection": [
                                    {"type": "Retraction in", "source": "MED", "id": "222"},
                                    {"type": "Comment in", "source": "MED", "id": "333"},
                                ]
                            },
                        },
                        {
                            "id": "444",
                            "source": "MED",
                            "title": "Corrected paper",
                            "abstractText": TEXT_CORRECTED,
                            "doi": CORRECTED_DOI,
                            "pubYear": "2020",
                            "pubTypeList": {"pubType": ["Journal Article"]},
                            "commentCorrectionList": {
                                "commentCorrection": [
                                    {"type": "Erratum in", "source": "MED", "id": "555"},
                                ]
                            },
                        },
                    ]
                }
            }
        ),
    )

    records = EuropePMCConnector().search("anything", max_results=5)

    retracted, corrected = records
    assert retracted.retracted is True
    assert retracted.retracted_evidence == (
        "europepmc:pubType='Retracted Publication'; "
        "europepmc:commentCorrection='Retraction in'"
    )
    assert retracted.correction == ""
    assert corrected.retracted is False
    assert corrected.correction == "europepmc:commentCorrection='Erratum in' (MED/555)"


def test_europepmc_retraction_notice_itself_is_a_correction_flag(monkeypatch) -> None:
    install_fake_urlopen(
        monkeypatch,
        json.dumps(
            {
                "resultList": {
                    "result": [
                        {
                            "id": "999",
                            "source": "MED",
                            "title": "Retraction of a paper",
                            "abstractText": "Retraction notice for a withdrawn claim.",
                            "doi": "https://doi.org/10.1234/notice.1",
                            "pubYear": "1999",
                            "pubTypeList": {"pubType": ["Retraction of Publication"]},
                            "commentCorrectionList": {
                                "commentCorrection": [
                                    {"type": "Retraction of", "source": "MED", "id": "111"},
                                ]
                            },
                        }
                    ]
                }
            }
        ),
    )

    (record,) = EuropePMCConnector().search("anything", max_results=5)

    # A retraction notice retracts *another* work; this record stands, flagged.
    assert record.retracted is False
    assert record.correction == (
        "europepmc:pubType='Retraction of Publication'; "
        "europepmc:commentCorrection='Retraction of' (MED/111)"
    )


# --------------------------------------------------------------------------
# Ingest outcomes: retraction dropped and recorded, correction kept and flagged
# --------------------------------------------------------------------------


def test_exclusion_reason_is_retraction_first_then_paratext() -> None:
    assert exclusion_reason(PLAIN_SOURCE) is None
    assert exclusion_reason(RETRACTED_SOURCE) == (
        f"retracted (openalex:is_retracted=true doi={RETRACTED_DOI})"
    )
    both = SourceRecord(
        url="https://example.test/both",
        title="Both",
        text=TEXT_RETRACTED,
        retracted=True,
        retracted_evidence="openalex:is_retracted=true",
        paratext=True,
        paratext_evidence="openalex:is_paratext=true",
    )
    assert exclusion_reason(both) == "retracted (openalex:is_retracted=true)"


def test_partition_sources_names_the_doi_and_the_reason() -> None:
    kept, excluded = partition_sources([PLAIN_SOURCE, RETRACTED_SOURCE])

    assert kept == [PLAIN_SOURCE]
    assert [item.to_dict() for item in excluded] == [
        {
            "url": "https://example.test/retracted",
            "title": "Withdrawn claim",
            "doi": RETRACTED_DOI,
            "reason": f"retracted (openalex:is_retracted=true doi={RETRACTED_DOI})",
            "sources": [],
        }
    ]


def test_retracted_doi_is_dropped_and_reason_lands_in_the_run_record(tmp_path) -> None:
    multi = MultiConnector(
        [("openalex", FakeConnector({"q": [RETRACTED_SOURCE, PLAIN_SOURCE]}))]
    )

    payload = research_cli.run_research("q", connector=multi, out=tmp_path)

    assert payload["status"] == "awaiting_synthesis"
    assert [source["doi"] for source in payload["archived_sources"]] == [PLAIN_DOI]
    assert payload["collection"]["excluded"] == [
        {
            "url": "https://example.test/retracted",
            "title": "Withdrawn claim",
            "doi": RETRACTED_DOI,
            "reason": f"retracted (openalex:is_retracted=true doi={RETRACTED_DOI})",
            "sources": ["openalex"],
        }
    ]

    run = json.loads((tmp_path / "run.json").read_text(encoding="utf-8"))
    assert run["collection"]["excluded"][0]["doi"] == RETRACTED_DOI
    assert run["collection"]["excluded"][0]["reason"].startswith("retracted (")
    prompt = (tmp_path / "prompt.md").read_text(encoding="utf-8")
    assert TEXT_PLAIN in prompt
    assert TEXT_RETRACTED not in prompt


def test_correction_is_recorded_and_flagged_not_dropped(tmp_path) -> None:
    multi = MultiConnector(
        [("openalex", FakeConnector({"q": [CORRECTED_SOURCE, PLAIN_SOURCE]}))]
    )

    payload = research_cli.run_research("q", connector=multi, out=tmp_path)

    assert payload["collection"]["excluded"] == []
    corrected = payload["archived_sources"][0]
    assert corrected["doi"] == CORRECTED_DOI
    assert corrected["correction"] == "openalex:type=erratum"
    assert "correction" not in payload["archived_sources"][1]
    prompt = (tmp_path / "prompt.md").read_text(encoding="utf-8")
    assert "correction='openalex:type=erratum'" in prompt
    assert "Retracted works are not in this list at all." in prompt


def test_a_normal_paper_is_unaffected() -> None:
    multi = MultiConnector([("fake", FakeConnector({"q": [PLAIN_SOURCE]}))])

    payload = research_cli.run_research(
        "q",
        connector=multi,
        synthesizer=citing_synthesizer(
            paper_id_for_url(PLAIN_SOURCE.url), "rec-0", TEXT_PLAIN
        ),
    )

    assert payload["collection"]["excluded"] == []
    assert payload["summary"]["kept"] == 1
    assert payload["summary"]["dropped"] == 0
    assert research_cli.exit_code_for(payload) == research_cli.EXIT_OK


def test_paratext_record_is_dropped_and_recorded() -> None:
    paratext = SourceRecord(
        url="https://example.test/toc",
        title="Table of contents",
        text=TEXT_PARATEXT,
        doi="https://doi.org/10.1234/toc.1",
        paratext=True,
        paratext_evidence="openalex:is_paratext=true",
    )

    payload = research_cli.run_research(
        "q", connector=MultiConnector([("openalex", FakeConnector({"q": [paratext]}))])
    )

    assert payload["archived_sources"] == []
    assert payload["collection"]["excluded"] == [
        {
            "url": "https://example.test/toc",
            "title": "Table of contents",
            "doi": "https://doi.org/10.1234/toc.1",
            "reason": "paratext (openalex:is_paratext=true)",
            "sources": ["openalex"],
        }
    ]


def test_a_retraction_survives_the_fan_out_merge() -> None:
    # The first connector does not know the work was retracted; the second does.
    first = SourceRecord(
        url="https://example.test/retracted",
        title="Withdrawn claim",
        text=TEXT_RETRACTED,
        doi=RETRACTED_DOI,
    )
    second = SourceRecord(
        url="https://example.test/retracted-europepmc",
        title="Withdrawn claim",
        text=TEXT_RETRACTED,
        doi=RETRACTED_DOI,
        retracted=True,
        retracted_evidence="europepmc:pubType='Retracted Publication'",
    )
    multi = MultiConnector(
        [
            ("openalex", FakeConnector({"q": [first]})),
            ("europepmc", FakeConnector({"q": [second]})),
        ]
    )

    payload = research_cli.run_research("q", connector=multi)

    assert payload["archived_sources"] == []
    excluded = payload["collection"]["excluded"]
    assert len(excluded) == 1
    assert excluded[0]["doi"] == RETRACTED_DOI
    assert excluded[0]["sources"] == ["openalex", "europepmc"]
    assert excluded[0]["reason"] == (
        "retracted (europepmc:pubType='Retracted Publication')"
    )


def test_citing_a_withheld_record_names_the_retraction() -> None:
    # A synthesizer handed an older prompt cites the retracted work: the item is
    # dropped, and the reason says why instead of "does not resolve".
    multi = MultiConnector([("fake", FakeConnector({"q": [RETRACTED_SOURCE]}))])
    synthesizer = citing_synthesizer(
        paper_id_for_url(RETRACTED_SOURCE.url), "rec-0", TEXT_RETRACTED
    )

    payload = research_cli.run_research("q", connector=multi, synthesizer=synthesizer)

    assert payload["status"] == "synthesized"
    assert payload["evidence_map"]["evidence_items"] == []
    (verdict,) = payload["verify_report"]["verdicts"]
    assert verdict["action"] == "dropped"
    assert verdict["reason"] == (
        "record is withheld at ingest: "
        f"retracted (openalex:is_retracted=true doi={RETRACTED_DOI})"
    )


def test_retraction_metadata_round_trips_through_a_mapping() -> None:
    multi = MultiConnector(
        [
            (
                "openalex",
                FakeConnector(
                    {
                        "q": [
                            {
                                "url": "https://example.test/retracted",
                                "title": "Withdrawn claim",
                                "text": TEXT_RETRACTED,
                                "doi": RETRACTED_DOI,
                                "retracted": True,
                                "retracted_evidence": "openalex:is_retracted=true",
                            }
                        ]
                    }
                ),
            )
        ]
    )

    payload = research_cli.run_research("q", connector=multi)

    assert payload["archived_sources"] == []
    assert payload["collection"]["excluded"][0]["reason"] == (
        "retracted (openalex:is_retracted=true)"
    )
