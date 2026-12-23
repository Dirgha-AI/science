"""Referee mode (SCI-08): the strongest falsification attempt per claim.

The rest of the evidence pipeline asks whether a quote is verbatim, whether a
sweep converged and whether a source was retracted. None of it asks the
adversarial question a referee asks first: *what is the strongest evidence
against this claim, and what happened when it was tried?* This module does, and
it records the attempt next to the claim so a reader sees both.

One verdict per claim (an ``explanations`` entry in the evidence map), each with
one of four outcomes:

* ``falsified`` -- a record cited in the attempt contradicts the claim and no
  cited record supports it. The claim is not merely weak; the map's own
  evidence is against it.
* ``weakened`` -- the map records disagreement about the claim: cited records
  both support and contradict it, or a ``cross_document_conflicts`` entry puts
  the claim's evidence on one side of a documented conflict. The claim is not
  established either way.
* ``survived`` -- a grounded attempt was run and no cited record contradicts the
  claim. This is survival *of this attempt against this map*, not verification:
  a map can be silent, thin or wrong, and the verdict says so in ``reason``.
* ``untestable`` -- the map holds no record that could bear on the claim, so no
  attempt can be cited. This is recorded as an absence, never filled in with
  invented evidence. A claim whose records all carry the ``unclear`` stance is
  also ``untestable``, but there the attempt is grounded: it cites those
  records and says why they settle nothing.

Grounding is a hard rule: an attempt with no citation is not an attempt.
:class:`FalsificationAttempt` refuses to exist without one, and an injected
``attacker`` (a model, in production) whose proposal cites nothing or cites an
``evidence_id`` absent from the map raises instead of being recorded
(:class:`UncitedAttemptError`, :class:`UnresolvableCitationError`). Where the
map offers nothing to cite, :class:`RefereeVerdict` carries ``attempt: None``
and the outcome must be ``untestable`` -- a shape that cannot launder a missing
attempt into a passed one.

The outcome is derived only from stances already recorded in the map -- an
``attacker`` may sharpen the attempt, never award itself the verdict -- and the
referee never re-reads a quote to decide who is right.
"""

from __future__ import annotations

import inspect
from dataclasses import dataclass
from typing import Any, Callable, Literal, Mapping

__all__ = [
    "Attacker",
    "Claim",
    "FalsificationAttempt",
    "RefereeReport",
    "RefereeVerdict",
    "UncitedAttemptError",
    "UnresolvableCitationError",
    "outcome_vocabulary",
    "referee_evidence_map",
]

Outcome = Literal["survived", "weakened", "falsified", "untestable"]
AttemptKind = Literal["contradiction", "conflict", "support_only", "indeterminate"]

OUTCOMES: tuple[str, ...] = ("falsified", "weakened", "survived", "untestable")
ATTEMPT_KINDS: tuple[str, ...] = (
    "contradiction",
    "conflict",
    "support_only",
    "indeterminate",
)

OUTCOME_MEANINGS: dict[str, str] = {
    "falsified": (
        "a cited record contradicts the claim and no cited record supports it: "
        "the map's own evidence is against the claim"
    ),
    "weakened": (
        "the map records disagreement about the claim -- supporting and "
        "contradicting records, or a documented cross-document conflict -- so "
        "the claim is not established"
    ),
    "survived": (
        "a grounded falsification attempt found no cited record that contradicts "
        "the claim; survival is relative to these records and is not verification"
    ),
    "untestable": (
        "the map holds no record that could bear on the claim, so no attempt can "
        "be cited; the absence is recorded rather than filled in"
    ),
}

# Canonical attacker contract: attacker(claim, items) -> proposal.
Attacker = Callable[..., Any]

_STANCE_SUPPORTS = "supports"
_STANCE_CONTRADICTS = "contradicts"


class UncitedAttemptError(ValueError):
    """A falsification attempt was offered with no citation."""


class UnresolvableCitationError(ValueError):
    """A falsification attempt cites an evidence id absent from the map."""


def outcome_vocabulary() -> dict[str, str]:
    """The four outcomes and what each one means, for a reader of the record."""

    return dict(OUTCOME_MEANINGS)


@dataclass(frozen=True)
class Claim:
    """One claim from the evidence map: an ``explanations`` entry."""

    claim_id: str
    label: str
    rationale: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.claim_id, str) or not self.claim_id.strip():
            raise ValueError("Claim.claim_id must be a non-empty string")
        if not isinstance(self.label, str) or not self.label.strip():
            raise ValueError("Claim.label must be a non-empty string")

    def to_dict(self) -> dict[str, str]:
        return {
            "claim_id": self.claim_id,
            "label": self.label,
            "rationale": self.rationale,
        }


@dataclass(frozen=True)
class FalsificationAttempt:
    """A grounded attempt: what would make the claim wrong, and on which records.

    A construction with no citation raises :class:`UncitedAttemptError`; that
    is the whole point of the class, so it is checked before anything else.
    """

    claim_id: str
    test: str
    cites: tuple[str, ...]
    kind: AttemptKind

    def __post_init__(self) -> None:
        if not isinstance(self.claim_id, str) or not self.claim_id.strip():
            raise ValueError("FalsificationAttempt.claim_id must be a non-empty string")
        if not isinstance(self.test, str) or not self.test.strip():
            raise ValueError(
                "FalsificationAttempt.test must state what would make the claim wrong"
            )
        if self.kind not in ATTEMPT_KINDS:
            raise ValueError(
                f"FalsificationAttempt.kind must be one of {list(ATTEMPT_KINDS)}, "
                f"got {self.kind!r}"
            )
        cites = tuple(self.cites)
        if not cites:
            raise UncitedAttemptError(
                f"falsification attempt for claim {self.claim_id!r} cites no "
                "evidence: an uncited attempt is not an attempt"
            )
        for evidence_id in cites:
            if not isinstance(evidence_id, str) or not evidence_id.strip():
                raise ValueError(
                    "FalsificationAttempt.cites must hold non-empty evidence ids"
                )
        object.__setattr__(self, "cites", cites)

    def to_dict(self) -> dict[str, Any]:
        return {"test": self.test, "kind": self.kind, "cites": list(self.cites)}


@dataclass(frozen=True)
class RefereeVerdict:
    """One claim, the attempt made against it, and what happened."""

    claim: Claim
    outcome: Outcome
    reason: str
    attempt: FalsificationAttempt | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.claim, Claim):
            raise TypeError("RefereeVerdict.claim must be a Claim")
        if self.outcome not in OUTCOMES:
            raise ValueError(
                f"RefereeVerdict.outcome must be one of {list(OUTCOMES)}, "
                f"got {self.outcome!r}"
            )
        if not isinstance(self.reason, str) or not self.reason.strip():
            raise ValueError("RefereeVerdict.reason must be a non-empty string")
        if self.attempt is None:
            if self.outcome != "untestable":
                raise ValueError(
                    f"claim {self.claim.claim_id!r} has outcome {self.outcome!r} but "
                    "no attempt: only 'untestable' may be recorded without a "
                    "grounded falsification attempt"
                )
        else:
            if not isinstance(self.attempt, FalsificationAttempt):
                raise TypeError("RefereeVerdict.attempt must be a FalsificationAttempt")
            if self.attempt.claim_id != self.claim.claim_id:
                raise ValueError(
                    "attempt.claim_id "
                    f"{self.attempt.claim_id!r} does not match claim "
                    f"{self.claim.claim_id!r}"
                )

    @property
    def grounded(self) -> bool:
        return self.attempt is not None

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim_id": self.claim.claim_id,
            "claim": self.claim.label,
            "outcome": self.outcome,
            "reason": self.reason,
            "attempt": None if self.attempt is None else self.attempt.to_dict(),
        }


@dataclass(frozen=True)
class RefereeReport:
    """The referee block: one verdict per claim, plus the outcome vocabulary."""

    claims: tuple[RefereeVerdict, ...]

    def __post_init__(self) -> None:
        verdicts = tuple(self.claims)
        for verdict in verdicts:
            if not isinstance(verdict, RefereeVerdict):
                raise TypeError("RefereeReport.claims must contain RefereeVerdict objects")
        object.__setattr__(self, "claims", verdicts)

    @property
    def summary(self) -> dict[str, int]:
        counts = {outcome: 0 for outcome in OUTCOMES}
        for verdict in self.claims:
            counts[verdict.outcome] += 1
        counts["claims"] = len(self.claims)
        return counts

    def outcome_for(self, claim_id: str) -> RefereeVerdict:
        for verdict in self.claims:
            if verdict.claim.claim_id == claim_id:
                return verdict
        raise KeyError(f"no referee verdict for claim {claim_id!r}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "claims": [verdict.to_dict() for verdict in self.claims],
            "summary": self.summary,
            "outcomes": outcome_vocabulary(),
        }


def _claims(evidence_map: Mapping[str, Any]) -> list[Claim]:
    claims: list[Claim] = []
    explanations = evidence_map.get("explanations") or []
    if not isinstance(explanations, list):
        return claims
    for index, explanation in enumerate(explanations):
        if not isinstance(explanation, Mapping):
            raise TypeError(f"explanations[{index}] is not an object")
        claim_id = explanation.get("explanation_id")
        label = explanation.get("label") or explanation.get("rationale")
        if not isinstance(claim_id, str) or not claim_id.strip():
            raise ValueError(f"explanations[{index}] has no explanation_id")
        if not isinstance(label, str) or not label.strip():
            raise ValueError(f"explanations[{index}] has no label or rationale")
        rationale = explanation.get("rationale")
        claims.append(
            Claim(
                claim_id=claim_id,
                label=label,
                rationale=rationale if isinstance(rationale, str) else "",
            )
        )
    return claims


def _items_for(evidence_map: Mapping[str, Any], claim_id: str) -> list[dict[str, Any]]:
    items = evidence_map.get("evidence_items") or []
    if not isinstance(items, list):
        return []
    return [
        item
        for item in items
        if isinstance(item, Mapping)
        and str(item.get("explanation_id", "")) == claim_id
        and isinstance(item.get("evidence_id"), str)
        and str(item.get("evidence_id")).strip()
    ]


def _conflicts_for(
    evidence_map: Mapping[str, Any], evidence_ids: set[str]
) -> list[dict[str, Any]]:
    conflicts = evidence_map.get("cross_document_conflicts") or []
    if not isinstance(conflicts, list):
        return []
    found: list[dict[str, Any]] = []
    for conflict in conflicts:
        if not isinstance(conflict, Mapping):
            continue
        sides = {
            side: [
                str(value)
                for value in (conflict.get(side) or [])
                if isinstance(value, str) and value.strip()
            ]
            for side in ("side_a", "side_b")
        }
        if evidence_ids & (set(sides["side_a"]) | set(sides["side_b"])):
            found.append({"conflict": conflict, "sides": sides})
    return found


def _stance(item: Mapping[str, Any]) -> str:
    return str(item.get("stance", ""))


def _ids(items: list[dict[str, Any]]) -> tuple[str, ...]:
    return tuple(str(item["evidence_id"]) for item in items)


def _test_sentence(claim: Claim, kind: AttemptKind) -> str:
    label = claim.label
    if kind == "contradiction":
        return (
            f"the claim {label!r} is wrong if a record in this map reports a "
            "result that contradicts it, and the map records such a record"
        )
    if kind == "conflict":
        return (
            f"the claim {label!r} is wrong if the records disagree on its subject "
            "and the claim rests on one side of a documented conflict"
        )
    if kind == "support_only":
        return (
            f"the claim {label!r} is wrong if a record in this map reports a "
            "result that contradicts it; the attempt searched the map's records "
            "and none does"
        )
    return (
        f"the claim {label!r} is wrong if a record in this map states a "
        "determinate result about it; the records attached to it do not"
    )


def _derive(
    claim: Claim, items: list[dict[str, Any]], conflicts: list[dict[str, Any]]
) -> tuple[Outcome, AttemptKind, tuple[str, ...], str]:
    """Outcome, kind, citations and reason from the map's own recorded stances."""

    supporting = [item for item in items if _stance(item) == _STANCE_SUPPORTS]
    contradicting = [item for item in items if _stance(item) == _STANCE_CONTRADICTS]
    indeterminate = [item for item in items if _stance(item) not in (
        _STANCE_SUPPORTS,
        _STANCE_CONTRADICTS,
    )]
    other_side: list[str] = []
    for entry in conflicts:
        sides = entry["sides"]
        claim_ids = {str(item["evidence_id"]) for item in items}
        for side in ("side_a", "side_b"):
            other_side.extend(
                value for value in sides[side] if value not in claim_ids
            )

    if contradicting:
        cites = _ids(contradicting) + _ids(supporting)
        if supporting:
            return (
                "weakened",
                "contradiction",
                cites,
                f"{len(contradicting)} cited record(s) contradict the claim "
                f"({', '.join(_ids(contradicting))}) while "
                f"{len(supporting)} support it ({', '.join(_ids(supporting))}): "
                "the map records disagreement, so the claim is not established",
            )
        return (
            "falsified",
            "contradiction",
            cites,
            f"{len(contradicting)} cited record(s) contradict the claim "
            f"({', '.join(_ids(contradicting))}) and no record in this map "
            "supports it",
        )

    if conflicts and (supporting or indeterminate):
        cites = tuple(dict.fromkeys(list(_ids(supporting) + _ids(indeterminate)) + other_side))
        return (
            "weakened",
            "conflict",
            cites,
            "cross_document_conflicts places this claim's evidence on one side of "
            "a documented conflict ("
            + ", ".join(str(entry["conflict"].get("conflict_id", "?")) for entry in conflicts)
            + "): the map records that the subject is disputed",
        )

    if supporting:
        return (
            "survived",
            "support_only",
            _ids(supporting),
            f"{len(supporting)} cited record(s) support the claim "
            f"({', '.join(_ids(supporting))}) and no record in this map "
            "contradicts it; survival is relative to these records and is not "
            "verification",
        )

    return (
        "untestable",
        "indeterminate",
        _ids(indeterminate),
        f"{len(indeterminate)} record(s) are attached to the claim "
        f"({', '.join(_ids(indeterminate))}) but none carries a determinate "
        "stance, so the attempt neither lands nor is refuted",
    )


def _call_attacker(
    attacker: Attacker, claim: Claim, items: list[dict[str, Any]], evidence_map: Mapping[str, Any]
) -> Any:
    try:
        parameters = list(inspect.signature(attacker).parameters.values())
    except (TypeError, ValueError):
        return attacker(claim, items)
    positional = [
        parameter
        for parameter in parameters
        if parameter.kind
        in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    if any(p.kind is inspect.Parameter.VAR_POSITIONAL for p in parameters):
        return attacker(claim, items)
    if len(positional) >= 3:
        return attacker(claim, items, evidence_map)
    if len(positional) == 2:
        return attacker(claim, items)
    if len(positional) == 1:
        return attacker(claim)
    return attacker()


def _proposal(
    proposal: Any, claim: Claim, known_ids: set[str]
) -> FalsificationAttempt:
    """Validate one attacker proposal; uncited or unresolvable ones are refused."""

    if isinstance(proposal, FalsificationAttempt):
        data: Mapping[str, Any] = proposal.to_dict()
    elif isinstance(proposal, Mapping):
        data = proposal
    else:
        raise TypeError(
            "attacker must return a mapping with test/cites (and optional kind) "
            f"or a FalsificationAttempt, got {type(proposal).__name__}"
        )

    test = data.get("test")
    if not isinstance(test, str) or not test.strip():
        raise ValueError(
            f"attacker proposal for claim {claim.claim_id!r} must state "
            "'test': what would have to be true for the claim to be wrong"
        )
    raw_cites = data.get("cites")
    if isinstance(raw_cites, str):
        raw_cites = [raw_cites]
    cites = tuple(
        str(value).strip() for value in (raw_cites or []) if str(value).strip()
    )
    if not cites:
        raise UncitedAttemptError(
            f"attacker proposal for claim {claim.claim_id!r} cites no evidence: "
            "an uncited falsification attempt is not an attempt"
        )
    unknown = [evidence_id for evidence_id in cites if evidence_id not in known_ids]
    if unknown:
        raise UnresolvableCitationError(
            f"attacker proposal for claim {claim.claim_id!r} cites evidence not in "
            f"the map: {', '.join(unknown)}"
        )
    kind = data.get("kind") or "contradiction"
    return FalsificationAttempt(
        claim_id=claim.claim_id, test=test, cites=cites, kind=kind
    )


def referee_evidence_map(
    evidence_map: Mapping[str, Any],
    *,
    attacker: Attacker | None = None,
) -> RefereeReport:
    """Referee every claim in ``evidence_map``; one strongest attempt each.

    Without an ``attacker`` the attempt is derived deterministically from the
    stances the map already records. An ``attacker`` (a model, in production) may
    propose a sharper attempt, but only a cited one: its proposal must name at
    least one ``evidence_id`` present in the map, or the call raises. The
    outcome is always derived from the claim's own recorded stances and the
    map's conflicts, so the attacker can sharpen the question but cannot award
    itself the verdict.
    """

    if not isinstance(evidence_map, Mapping):
        raise TypeError(
            f"evidence_map must be a mapping, got {type(evidence_map).__name__}"
        )
    if attacker is not None and not callable(attacker):
        raise TypeError("attacker must be callable or None")

    items_all = evidence_map.get("evidence_items") or []
    known_ids = {
        str(item.get("evidence_id"))
        for item in items_all
        if isinstance(item, Mapping)
        and isinstance(item.get("evidence_id"), str)
        and str(item.get("evidence_id")).strip()
    }

    verdicts: list[RefereeVerdict] = []
    for claim in _claims(evidence_map):
        items = _items_for(evidence_map, claim.claim_id)
        conflicts = _conflicts_for(
            evidence_map, {str(item["evidence_id"]) for item in items}
        )
        if not items and not conflicts:
            verdicts.append(
                RefereeVerdict(
                    claim=claim,
                    outcome="untestable",
                    reason=(
                        "the evidence map holds no record that could bear on this "
                        "claim, so no falsification attempt can be cited"
                    ),
                    attempt=None,
                )
            )
            continue

        outcome, kind, cites, reason = _derive(claim, items, conflicts)
        attempt = FalsificationAttempt(
            claim_id=claim.claim_id,
            test=_test_sentence(claim, kind),
            cites=cites,
            kind=kind,
        )

        if attacker is not None:
            attempt = _proposal(
                _call_attacker(attacker, claim, items, evidence_map), claim, known_ids
            )

        verdicts.append(
            RefereeVerdict(
                claim=claim, outcome=outcome, reason=reason, attempt=attempt
            )
        )

    return RefereeReport(claims=tuple(verdicts))
