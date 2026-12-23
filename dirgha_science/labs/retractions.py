"""Source admissibility at ingest: retraction and correction awareness (SCI-02).

The citation contract in ``contextdesk/citations.py`` proves a quote is
verbatim in the retrieved text. It cannot see that the work was retracted, so a
run citing a retracted paper with a byte-perfect quote passes every check this
repository has. This module closes that gap at the point where a connector
result becomes a citable record.

Three kinds of publisher signal, two different outcomes:

* **Retraction** (``SourceRecord.retracted``) -- the publisher has withdrawn the
  claim. No verbatim quote can support it, so the source is *dropped* from the
  corpus and recorded in the run's ``excluded_sources`` list with its DOI, url,
  title, provenance and the exact evidence string that flagged it (e.g.
  ``"retracted (openalex:is_retracted=true doi=10.1016/s0140-6736(97)11096-0)"``).
  A reader can see what was excluded and why; nothing is skipped silently.
* **Correction** (``SourceRecord.correction``) -- an erratum, corrigendum or
  expression of concern. It is *recorded, not dropped*: the paper still stands,
  its retrieved abstract is usually unaffected (indexes serve the corrected
  text), and dropping it would throw away valid evidence while hiding that a
  correction exists. The notice is carried into the archived manifest and into
  the synthesis prompt header, so a claim drawn from a corrected paper can be
  qualified instead of quietly asserted. The asymmetry with retraction is
  deliberate: a retraction withdraws the claim's support, a correction only puts
  a caveat on it.
* **Paratext** (``SourceRecord.paratext``) -- front matter, masthead, table of
  contents; not a citable research record. Dropped like a retraction and
  recorded the same way.

Fail open on the metadata, never on a known retraction: a missing or malformed
``is_retracted`` field reads as "no claim" and the record is kept, but any value
that does state a retraction is honoured. Connector-side parsing is in
``labs/connectors.py`` (``flag_value`` and the per-source helpers), so no second
HTTP path is introduced: the fields ride along in the payload the connector
already fetches.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

__all__ = [
    "ExcludedSource",
    "exclusion_reason",
    "partition_sources",
]


def _field(source: Any, name: str, default: Any = "") -> Any:
    """Read ``name`` from a mapping or from an object with that attribute."""

    if isinstance(source, Mapping):
        return source.get(name, default)
    return getattr(source, name, default)


def _text(value: Any) -> str:
    """Whitespace-collapsed string (``None`` -> ``""``)."""

    return " ".join(str(value or "").split())


def exclusion_reason(source: Any) -> str | None:
    """Why ``source`` must not become a citable record, else ``None``.

    Retraction is checked first: a retracted work is dropped even when it also
    carries a correction notice, because the retraction is what withdraws the
    claim.
    """

    if bool(_field(source, "retracted", False)):
        evidence = _text(_field(source, "retracted_evidence"))
        return f"retracted ({evidence})" if evidence else "retracted"
    if bool(_field(source, "paratext", False)):
        evidence = _text(_field(source, "paratext_evidence"))
        return f"paratext ({evidence})" if evidence else "paratext"
    return None


@dataclass(frozen=True)
class ExcludedSource:
    """A source refused at ingest: named, with the reason and its evidence."""

    url: str
    title: str
    doi: str
    reason: str
    sources: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        """The run-record shape: the identifier, the notice, the reason."""

        return {
            "url": self.url,
            "title": self.title,
            "doi": self.doi,
            "reason": self.reason,
            "sources": list(self.sources),
        }


def partition_sources(records: Iterable[Any]) -> tuple[list[Any], list[ExcludedSource]]:
    """Split collected sources into citable records and recorded exclusions.

    The kept list preserves the original objects and their order, so the
    archiver still sees exactly what the connectors returned.
    """

    kept: list[Any] = []
    excluded: list[ExcludedSource] = []
    for record in records:
        reason = exclusion_reason(record)
        if reason is None:
            kept.append(record)
            continue
        sources = _field(record, "sources", ()) or ()
        if isinstance(sources, str):
            sources = (sources,)
        excluded.append(
            ExcludedSource(
                url=_text(_field(record, "url")),
                title=_text(_field(record, "title")),
                doi=_text(_field(record, "doi")),
                reason=reason,
                sources=tuple(
                    str(item).strip() for item in sources if str(item).strip()
                ),
            )
        )
    return kept, excluded
