"""Offline deep-research loop v1: injected search + synthesis, verified citations.

Flow (no network, no model call in this module)::

    question -> subquestions -> connector.search() per subquestion
             -> archive_sources()    (sha256 of text, dedupe by hash)
             -> CorpusRecord list    (built in memory, see below)
             -> synthesizer(prompt, records)   (injected, raw JSON string)
             -> contextdesk.verify.verify_evidence_map()

Reuse from the vendored ContextDesk engine: ``CorpusRecord`` and
``verify_evidence_map`` are the citation contract (identifiers must resolve,
quotes must be verbatim after whitespace normalisation, <= 300 chars).  The
dossier-specific ``SYSTEM_PROMPT``/``TASK_TEXT`` in ``contextdesk/prompt.py``
are deliberately *not* reused here: they are written for a fictional patient
dossier, whereas this loop answers a generic research question.  Only the
citation/evidence-map contract is carried over, via ``build_prompt`` below.

Licence note: corpus records are constructed directly as ``CorpusRecord``
objects in memory, bypassing ``contextdesk.citations.load_corpus`` (a JSONL
file loader).  The loader's checks -- non-empty string fields, section
allowlist, duplicate ``(paper_id, record_id)``, non-empty corpus -- are not
run on this path; ``build_corpus_records`` instead hardcodes the valid
section ``"abstract"`` and assigns unique sequential record ids. fetching
web text does not confer a known licence, so ``licence="UNKNOWN"`` is used
honestly rather than inventing rights metadata.  (``load_corpus`` itself only
requires a non-empty licence string; the in-memory construction is what
bypasses file validation here.)

Nothing is fabricated: with no synthesizer the loop returns
``evidence_map=None`` and ``status="awaiting_synthesis"``; a synthesizer that
raises or returns unparseable output yields ``status="synthesis_failed"``.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Callable, Iterable, Mapping, Protocol, Sequence, runtime_checkable

from .contextdesk.citations import CorpusRecord
from .contextdesk.verify import verify_evidence_map

__all__ = [
    "ArchivedSource",
    "DeepResearchLoop",
    "FakeConnector",
    "SearchConnector",
    "SourceRecord",
    "Synthesizer",
    "archive_sources",
    "build_corpus_records",
    "build_prompt",
    "paper_id_for_url",
]


@dataclass(frozen=True)
class SourceRecord:
    """One retrieved source: where it came from and its exact text."""

    url: str
    title: str
    text: str
    retrieved_at: str = ""


@runtime_checkable
class SearchConnector(Protocol):
    """Injected search backend. Implementations must not be assumed online."""

    def search(self, query: str, max_results: int = 5) -> list[SourceRecord]:
        ...


# A synthesizer receives the prompt text and the in-memory corpus records and
# returns a raw JSON string (a mapping is also accepted for convenience).
Synthesizer = Callable[[str, list[CorpusRecord]], "str | Mapping[str, Any]"]


@dataclass(frozen=True)
class ArchivedSource:
    """A source after archiving: identity + content hash, text preserved."""

    url: str
    title: str
    text: str
    sha256: str
    retrieved_at: str = ""

    @property
    def chars(self) -> int:
        return len(self.text)

    def to_dict(self, *, include_text: bool = False) -> dict[str, Any]:
        """Manifest shape ``{url, title, sha256, chars}`` used in run output."""

        payload: dict[str, Any] = {
            "url": self.url,
            "title": self.title,
            "sha256": self.sha256,
            "chars": self.chars,
        }
        if include_text:
            payload["text"] = self.text
            payload["retrieved_at"] = self.retrieved_at
        return payload

    # Mapping-style access (``a["sha256"]``, ``a.get("url")``) alongside the
    # attributes, so archived entries work as both records and dicts.
    def __getitem__(self, key: str) -> Any:
        return self.to_dict(include_text=True)[key]

    def __contains__(self, key: object) -> bool:
        return key in self.to_dict(include_text=True)

    def get(self, key: str, default: Any = None) -> Any:
        return self.to_dict(include_text=True).get(key, default)

    def keys(self):
        return self.to_dict(include_text=True).keys()

    def items(self):
        return self.to_dict(include_text=True).items()

    def values(self):
        return self.to_dict(include_text=True).values()


def _coerce_source(record: Any) -> SourceRecord:
    if isinstance(record, SourceRecord):
        return record
    if isinstance(record, ArchivedSource):
        return SourceRecord(
            url=record.url,
            title=record.title,
            text=record.text,
            retrieved_at=record.retrieved_at,
        )
    if isinstance(record, Mapping):
        return SourceRecord(
            url=str(record.get("url", "")),
            title=str(record.get("title", "")),
            text=str(record.get("text", "")),
            retrieved_at=str(record.get("retrieved_at", "") or ""),
        )
    if hasattr(record, "text") and hasattr(record, "url"):
        return SourceRecord(
            url=str(record.url),
            title=str(getattr(record, "title", "")),
            text=str(record.text),
            retrieved_at=str(getattr(record, "retrieved_at", "") or ""),
        )
    raise TypeError(f"cannot interpret source record of type {type(record).__name__!r}")


class FakeConnector:
    """Offline connector serving canned ``query -> records`` results.

    Unknown queries return ``[]`` (never raise), which is what makes the
    loop's unknown-subquestion path graceful.  Every query is recorded in
    ``queries`` for inspection by tests/callers.
    """

    def __init__(
        self,
        canned: Mapping[str, Any] | None = None,
        *,
        default_max_results: int = 5,
    ) -> None:
        self._canned: dict[str, list[SourceRecord]] = {}
        for query, records in (canned or {}).items():
            if isinstance(records, (SourceRecord, ArchivedSource, Mapping)):
                items: list[Any] = [records]
            else:
                items = list(records)
            self._canned[str(query)] = [_coerce_source(item) for item in items]
        self.default_max_results = default_max_results
        self.queries: list[str] = []

    def search(self, query: str, max_results: int | None = None) -> list[SourceRecord]:
        self.queries.append(query)
        if max_results is None:
            max_results = self.default_max_results
        limit = max(0, int(max_results))
        return list(self._canned.get(query, []))[:limit]


def archive_sources(records: Iterable[Any]) -> list[ArchivedSource]:
    """Archive sources, computing sha256 of each text and deduping by hash.

    First occurrence wins (its url/title/retrieved_at are kept); later
    records with byte-identical text are dropped regardless of url/title.
    Records with empty/whitespace-only text are skipped -- they can never
    support a verbatim quote.
    """

    seen: set[str] = set()
    archived: list[ArchivedSource] = []
    for raw in records:
        source = _coerce_source(raw)
        if not source.text.strip():
            continue
        digest = hashlib.sha256(source.text.encode("utf-8")).hexdigest()
        if digest in seen:
            continue
        seen.add(digest)
        archived.append(
            ArchivedSource(
                url=source.url,
                title=source.title,
                text=source.text,
                sha256=digest,
                retrieved_at=source.retrieved_at,
            )
        )
    return archived


def paper_id_for_url(url: str) -> str:
    """Stable short paper id derived from the url hash: ``src-<12 hex>``."""

    return f"src-{hashlib.sha256(str(url).encode('utf-8')).hexdigest()[:12]}"


def build_corpus_records(archived: Sequence[ArchivedSource]) -> list[CorpusRecord]:
    """Build in-memory corpus records from archived sources.

    ``record_id`` is ``rec-<i>`` (0-based, in archive order), ``paper_id``
    is derived from the url hash, ``section`` is ``"abstract"`` (the whole
    retrieved text is treated as the source's abstract/body span), and
    ``licence`` is ``"UNKNOWN"``.  Records are constructed directly --
    ``load_corpus`` file validation is bypassed; see the module docstring.
    """

    return [
        CorpusRecord(
            record_id=f"rec-{index}",
            paper_id=paper_id_for_url(source.url),
            licence="UNKNOWN",
            section="abstract",
            text=source.text,
        )
        for index, source in enumerate(archived)
    ]


def build_prompt(
    question: str,
    subquestions: Sequence[str],
    records: Sequence[CorpusRecord],
    archived_sources: Sequence[ArchivedSource] | None = None,
) -> str:
    """Synthesis prompt carrying the ContextDesk citation contract."""

    lines = [
        "You are a deep-research synthesiser. Answer the question using only "
        "the records listed below. Never invent identifiers or quotes.",
        "",
        "Every evidence item must cite paper_id AND record_id from the "
        "records below, with section exactly \"abstract\" and a verbatim "
        "quote (<= 300 characters) copied exactly from that record's text.",
        "Every evidence item's explanation_id must match an entry in "
        "explanations. cross_document_conflicts side_a/side_b may contain "
        "only evidence_id values that appear in evidence_items. If a claim "
        "cannot be cited, omit it from evidence_items and note it in gaps.",
        "Output only JSON shaped like: {\"explanations\": [{\"explanation_id\": "
        "\"exp-1\", \"label\": ..., \"rationale\": ...}], \"evidence_items\": "
        "[{\"evidence_id\": \"ev-1\", \"explanation_id\": \"exp-1\", \"stance\": "
        "\"supports\", \"paper_id\": ..., \"record_id\": ..., \"section\": "
        "\"abstract\", \"quote\": ..., \"claim_supported\": ...}], "
        "\"cross_document_conflicts\": [], \"gaps\": []}.",
        "",
        f"Question: {question}",
        "Subquestions:",
    ]
    lines.extend(f"- {subquestion}" for subquestion in subquestions)
    lines.append("")
    lines.append("Records:")
    if not records:
        lines.append("(no sources retrieved)")
    for index, record in enumerate(records):
        extra = ""
        if archived_sources is not None and index < len(archived_sources):
            source = archived_sources[index]
            extra = f" url={source.url} title={source.title!r} sha256={source.sha256}"
        lines.append(
            f"[{record.record_id} paper_id={record.paper_id} "
            f"section={record.section}{extra}]"
        )
        lines.append(record.text)
        lines.append("")
    return "\n".join(lines)


class DeepResearchLoop:
    """Collect -> archive/dedupe -> synthesise (injected) -> verify.

    ``connector`` is any ``SearchConnector``; ``synthesizer`` is an optional
    callable ``(prompt, records) -> raw JSON str``.  Without a synthesizer,
    :meth:`run` still collects and archives sources but never fabricates an
    evidence map: it returns ``evidence_map=None``, ``verify_report=None``
    and ``status="awaiting_synthesis"``.
    """

    def __init__(
        self,
        connector: SearchConnector,
        synthesizer: Synthesizer | None = None,
        *,
        max_results: int = 5,
        max_results_per_subquestion: int | None = None,
    ) -> None:
        if connector is None:
            raise TypeError("connector is required")
        if synthesizer is not None and not callable(synthesizer):
            raise TypeError("synthesizer must be callable or None")
        self.connector = connector
        self.synthesizer = synthesizer
        effective = (
            max_results if max_results_per_subquestion is None else max_results_per_subquestion
        )
        if int(effective) < 0:
            raise ValueError("max_results must be >= 0")
        self.max_results = int(effective)

    def run(
        self,
        question: str,
        subquestions: Sequence[str] | None = None,
        *,
        max_results: int | None = None,
    ) -> dict[str, Any]:
        if not isinstance(question, str) or not question.strip():
            raise ValueError("question must be a non-empty string")

        # Decompose: explicit subquestions, else the question itself.
        subs: list[str] = []
        for subquestion in list(subquestions) if subquestions else [question]:
            text = str(subquestion).strip()
            if text:
                subs.append(text)
        if not subs:
            subs = [question.strip()]

        limit = self.max_results if max_results is None else int(max_results)
        if limit < 0:
            raise ValueError("max_results must be >= 0")

        collected: list[Any] = []
        for subquestion in subs:
            results = self.connector.search(subquestion, limit)
            if results is None:
                continue
            if isinstance(results, (SourceRecord, ArchivedSource, Mapping)):
                collected.append(results)
            else:
                collected.extend(results)

        archived = archive_sources(collected)
        records = build_corpus_records(archived)

        result: dict[str, Any] = {
            "question": question,
            "subquestions": subs,
            "archived_sources": [source.to_dict() for source in archived],
            "evidence_map": None,
            "verify_report": None,
            "status": "awaiting_synthesis",
        }
        if self.synthesizer is None:
            return result

        prompt = build_prompt(question, subs, records, archived)
        try:
            raw = self.synthesizer(prompt, records)
        except Exception as exc:  # never fabricate on synthesizer failure
            result["status"] = "synthesis_failed"
            result["error"] = f"synthesizer raised {type(exc).__name__}: {exc}"
            return result

        try:
            if isinstance(raw, Mapping):
                parsed: Any = dict(raw)
            elif isinstance(raw, str):
                parsed = json.loads(raw)
            else:
                raise TypeError(f"synthesizer returned {type(raw).__name__}, expected JSON str")
            if not isinstance(parsed, dict):
                raise ValueError("synthesizer output is not a JSON object")
        except Exception as exc:
            result["status"] = "synthesis_failed"
            result["error"] = f"synthesizer output is not a JSON object: {exc}"
            return result

        verified, report = verify_evidence_map(parsed, records)
        result["evidence_map"] = verified
        result["verify_report"] = report.to_dict()
        result["status"] = "synthesized"
        return result
