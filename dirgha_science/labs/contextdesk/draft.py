"""Draft prose from a verified evidence map, with a citation on every claim.

A draft that looks cited and a draft that is cited are different artifacts. The
difference is enforced here, in two places:

* :func:`draft_from_evidence_map` refuses to build anything from an evidence map
  that did not verify, and cites every claim sentence to evidence ids the map
  itself carries.
* :func:`audit_draft` reads a draft back - the one this module built, or one a
  model wrote - and names every sentence whose citation does not resolve in the
  map.

Nothing is accepted on trust: the builder audits its own output before returning
it, so a bug in the builder is a refusal, not an uncited sentence. A sentence
with no citation, or a citation to an evidence id the map does not contain, is
rejected with a named reason and the offending span.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Mapping

# Refusal reasons. Stable strings: a report quotes them verbatim.
NOT_VERIFIED_NO_REPORT = "evidence map is not verified: no verify report was supplied"
NOT_VERIFIED_FAILED = (
    "evidence map is not verified: the verify report records {unresolved} unresolved item(s)"
)
NOT_VERIFIED_MISSING_VERDICT = (
    "evidence map is not verified: {evidence_id} has no verdict in the verify report"
)
NOT_VERIFIED_DROPPED = "evidence map is not verified: the verifier dropped {evidence_id}"
UNCITED_SENTENCE = "claim sentence has no citation: {span}"
UNRESOLVED_CITATION = "citation does not resolve in the evidence map: [{evidence_id}] in {span}"
UNCITABLE_EXPLANATION = "explanation {explanation_id} has no verified evidence item to cite"

CODE_NOT_VERIFIED = "not_verified"
CODE_UNCITED_SENTENCE = "uncited_sentence"
CODE_UNRESOLVED_CITATION = "unresolved_citation"
CODE_UNCITABLE_EXPLANATION = "uncitable_explanation"

# A citation marker is a bracketed evidence id; anything else in brackets is
# ordinary prose and is left alone.
CITATION_RE = re.compile(r"\[([A-Za-z0-9][A-Za-z0-9._:-]*)\]")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
BULLET_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+")

EXCLUDED_GAP = "gap"
EXCLUDED_SYNTHESIS = "model_synthesis_claim"


class DraftRefused(ValueError):
    """A draft, or the evidence map it would be built from, broke the rule."""

    def __init__(
        self,
        code: str,
        reason: str,
        *,
        span: str | None = None,
        evidence_id: str | None = None,
    ) -> None:
        super().__init__(reason)
        self.code = code
        self.reason = reason
        self.span = span
        self.evidence_id = evidence_id

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "reason": self.reason,
            "span": self.span,
            "evidence_id": self.evidence_id,
        }


@dataclass(frozen=True)
class DraftViolation:
    code: str
    reason: str
    span: str
    evidence_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "reason": self.reason,
            "span": self.span,
            "evidence_id": self.evidence_id,
        }


@dataclass(frozen=True)
class DraftSentence:
    text: str
    citations: tuple[str, ...] = ()
    heading: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "citations": list(self.citations),
            "heading": self.heading,
        }


@dataclass(frozen=True)
class Draft:
    """A draft and the census of what it says and what it left out."""

    markdown: str
    sentences: tuple[DraftSentence, ...]
    excluded: tuple[dict[str, str], ...] = ()

    @property
    def claims(self) -> tuple[DraftSentence, ...]:
        return tuple(sentence for sentence in self.sentences if not sentence.heading)

    def cited_ids(self) -> tuple[str, ...]:
        seen: dict[str, None] = {}
        for sentence in self.claims:
            for evidence_id in sentence.citations:
                seen.setdefault(evidence_id, None)
        return tuple(seen)

    def to_dict(self) -> dict[str, Any]:
        return {
            "markdown": self.markdown,
            "sentences": [sentence.to_dict() for sentence in self.sentences],
            "claims": len(self.claims),
            "cited_ids": list(self.cited_ids()),
            "excluded": [dict(entry) for entry in self.excluded],
        }


def _split_sentences(text: str) -> list[str]:
    """Split on sentence ends that fall outside a quoted span.

    A quote inside a claim legitimately contains full stops; splitting there
    would report an uncited fragment that is really the tail of a cited
    sentence. Quoted spans are therefore kept whole.
    """

    pieces: list[str] = []
    current: list[str] = []
    in_quote = False
    index = 0
    while index < len(text):
        char = text[index]
        current.append(char)
        if char == '"':
            in_quote = not in_quote
        elif not in_quote and char in ".!?":
            following = text[index + 1] if index + 1 < len(text) else ""
            if not following or following.isspace():
                boundary = index + 1
                while boundary < len(text) and text[boundary].isspace():
                    boundary += 1
                if boundary < len(text):
                    pieces.append(" ".join("".join(current).split()))
                    current = []
                    index = boundary
                    continue
        index += 1
    tail = " ".join("".join(current).split())
    if tail:
        pieces.append(tail)
    return [piece for piece in pieces if piece]


def _strip_terminal(text: str) -> str:
    stripped = text.strip()
    return stripped[:-1] if stripped and stripped[-1] in ".!?" else stripped


def _cited_sentence(body: str, evidence_ids: list[str]) -> str:
    """Keep the citation inside the sentence, before its closing full stop."""

    return f"{_strip_terminal(body)} {_cite(evidence_ids)}."


def parse_draft(markdown: str) -> tuple[DraftSentence, ...]:
    """Split a markdown draft into headings and claim sentences with citations."""

    sentences: list[DraftSentence] = []
    paragraph: list[str] = []

    def flush() -> None:
        if not paragraph:
            return
        text = " ".join(paragraph)
        paragraph.clear()
        for piece in _split_sentences(text):
            citations = tuple(dict.fromkeys(CITATION_RE.findall(piece)))
            sentences.append(DraftSentence(piece, citations))

    for raw in markdown.splitlines():
        line = raw.strip()
        if not line:
            flush()
            continue
        heading = HEADING_RE.match(line)
        if heading:
            flush()
            sentences.append(DraftSentence(heading.group(2).strip(), (), True))
            continue
        if BULLET_RE.match(line):
            flush()
            paragraph.append(BULLET_RE.sub("", line))
            flush()
            continue
        paragraph.append(line)
    flush()
    return tuple(sentences)


def _evidence_ids(evidence_map: Mapping[str, Any]) -> set[str]:
    return {
        str(item.get("evidence_id"))
        for item in evidence_map.get("evidence_items") or ()
        if isinstance(item, Mapping)
    }


def check_verified(
    evidence_map: Mapping[str, Any],
    verify_report: Mapping[str, Any] | None,
) -> None:
    """Raise :class:`DraftRefused` unless this exact map passed the verifier.

    The report is not decoration: every evidence item in the map must carry a
    ``kept`` or ``corrected`` verdict in it. A map with an item appended after it
    was verified fails here, which is the point.
    """

    if not isinstance(verify_report, Mapping):
        raise DraftRefused(CODE_NOT_VERIFIED, NOT_VERIFIED_NO_REPORT)
    unresolved = verify_report.get("unresolved_after")
    if verify_report.get("passed") is not True or unresolved != 0:
        raise DraftRefused(CODE_NOT_VERIFIED, NOT_VERIFIED_FAILED.format(unresolved=unresolved))

    verdicts: dict[str, str] = {}
    for verdict in verify_report.get("verdicts") or ():
        if isinstance(verdict, Mapping):
            verdicts[str(verdict.get("evidence_id"))] = str(verdict.get("action", ""))

    for evidence_id in _evidence_ids(evidence_map):
        action = verdicts.get(evidence_id)
        if action == "dropped":
            raise DraftRefused(
                CODE_NOT_VERIFIED,
                NOT_VERIFIED_DROPPED.format(evidence_id=evidence_id),
                evidence_id=evidence_id,
            )
        if action not in ("kept", "corrected"):
            raise DraftRefused(
                CODE_NOT_VERIFIED,
                NOT_VERIFIED_MISSING_VERDICT.format(evidence_id=evidence_id),
                evidence_id=evidence_id,
            )


def audit_draft(
    markdown: str,
    evidence_map: Mapping[str, Any],
) -> tuple[DraftViolation, ...]:
    """Every claim sentence without a resolving citation, with its span."""

    known = _evidence_ids(evidence_map)
    violations: list[DraftViolation] = []
    for sentence in parse_draft(markdown):
        if sentence.heading:
            continue
        if not sentence.citations:
            violations.append(
                DraftViolation(
                    CODE_UNCITED_SENTENCE,
                    UNCITED_SENTENCE.format(span=sentence.text),
                    sentence.text,
                )
            )
            continue
        for evidence_id in sentence.citations:
            if evidence_id not in known:
                violations.append(
                    DraftViolation(
                        CODE_UNRESOLVED_CITATION,
                        UNRESOLVED_CITATION.format(evidence_id=evidence_id, span=sentence.text),
                        sentence.text,
                        evidence_id,
                    )
                )
    return tuple(violations)


def validate_draft(markdown: str, evidence_map: Mapping[str, Any]) -> None:
    """Raise :class:`DraftRefused` on the first sentence that does not resolve."""

    violations = audit_draft(markdown, evidence_map)
    if violations:
        first = violations[0]
        raise DraftRefused(
            first.code, first.reason, span=first.span, evidence_id=first.evidence_id
        )


def _cite(evidence_ids: list[str]) -> str:
    return " ".join(f"[{evidence_id}]" for evidence_id in evidence_ids)


def draft_from_evidence_map(
    evidence_map: Mapping[str, Any],
    verify_report: Mapping[str, Any] | None,
    *,
    title: str = "Evidence draft",
) -> Draft:
    """Build a cited draft from a verified map, or refuse with a named reason.

    Sections follow the map: one section per explanation, its items as claims,
    then the cross-document conflicts. Gaps and the map's own uncited synthesis
    claims are not drafted - they would be claim sentences with nothing to cite -
    and are recorded in ``Draft.excluded`` with the reason instead of vanishing.
    """

    check_verified(evidence_map, verify_report)

    items: dict[str, dict[str, Any]] = {}
    by_explanation: dict[str, list[dict[str, Any]]] = {}
    for raw in evidence_map.get("evidence_items") or ():
        if not isinstance(raw, Mapping):
            continue
        item = dict(raw)
        evidence_id = str(item.get("evidence_id"))
        items[evidence_id] = item
        by_explanation.setdefault(str(item.get("explanation_id")), []).append(item)

    blocks: list[str] = [f"# {title}", ""]

    for explanation in evidence_map.get("explanations") or ():
        if not isinstance(explanation, Mapping):
            continue
        explanation_id = str(explanation.get("explanation_id"))
        supporting = by_explanation.get(explanation_id, [])
        if not supporting:
            raise DraftRefused(
                CODE_UNCITABLE_EXPLANATION,
                UNCITABLE_EXPLANATION.format(explanation_id=explanation_id),
                evidence_id=None,
            )
        label = str(explanation.get("label") or explanation_id).strip()
        body = str(explanation.get("rationale") or label).strip()
        confidence = explanation.get("confidence")
        quality = explanation.get("evidence_quality")
        blocks.append(f"## {label}")
        blocks.append("")
        framing = f"{_strip_terminal(body)} ({confidence} confidence, evidence quality {quality})"
        blocks.append(_cited_sentence(framing, [str(i.get("evidence_id")) for i in supporting]))
        blocks.append("")
        for item in supporting:
            evidence_id = str(item.get("evidence_id"))
            stance = item.get("stance")
            study_type = item.get("study_type")
            quote = _strip_terminal(str(item.get("quote") or ""))
            claim = _strip_terminal(str(item.get("claim_supported") or ""))
            blocks.append(f'- {claim} [{evidence_id}] ({study_type}, {stance}: "{quote}.")')
        blocks.append("")

    conflicts = [c for c in evidence_map.get("cross_document_conflicts") or () if isinstance(c, Mapping)]
    if conflicts:
        blocks.append("## Cross-document conflicts")
        blocks.append("")
        for conflict in conflicts:
            side_a = [str(i) for i in conflict.get("side_a") or ()]
            side_b = [str(i) for i in conflict.get("side_b") or ()]
            cited = list(dict.fromkeys(side_a + side_b))
            if not cited:
                continue
            topic = str(conflict.get("topic") or conflict.get("conflict_id") or "conflict").strip()
            because = _strip_terminal(str(conflict.get("why_it_matters") or "").strip())
            blocks.append(_cited_sentence(f"On {topic}, the map records a conflict: {because}", cited))
            blocks.append("")

    excluded: list[dict[str, str]] = []
    for gap in evidence_map.get("gaps") or ():
        if not isinstance(gap, Mapping):
            continue
        excluded.append(
            {
                "kind": EXCLUDED_GAP,
                "id": str(gap.get("gap_id") or "?"),
                "reason": "a gap is an absence in the record set and cites no evidence id",
            }
        )
    for position, claim in enumerate(evidence_map.get("model_synthesis_claims") or ()):
        if not isinstance(claim, Mapping):
            continue
        stated = str(claim.get("reason_no_citation") or "the map gives no reason").strip()
        excluded.append(
            {
                "kind": EXCLUDED_SYNTHESIS,
                "id": str(claim.get("claim_id") or f"model_synthesis_claims[{position}]"),
                "reason": f"the map states no citation: {stated}",
            }
        )

    markdown = "\n".join(blocks).rstrip() + "\n"
    draft = Draft(markdown, parse_draft(markdown), tuple(excluded))

    validate_draft(draft.markdown, evidence_map)
    return draft
