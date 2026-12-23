"""Provider-metering cross-check for worker token claims (redteam gap #5).

Workers self-report token/cost usage; that claim is untrusted. Two different
questions are answered here and never folded into one another:

``meter_verified``
    Did the number we report come from the provider's own usage report? Only a
    usage block parsed out of a provider response (or a flat ``tokens``/``usd``
    line from a provider log the operator supplies) sets it true. A worker
    claim, a price-table estimate and a defaulted zero never do; those record
    ``meter_verified: false`` plus a ``meter_reason``, so a reader can tell
    "not measured" from "measured zero".

``claim_match``
    Did the provider's number agree with the worker's claim within 1%? Reported
    beside the metered numbers (with ``discrepancy_pct``), never mixed into
    ``meter_verified``: a metered run that disagrees with the worker is still
    metered.

Field extraction covers the usage shapes actually returned in the wild:
OpenAI-style ``usage.prompt_tokens``/``completion_tokens`` (plus
``completion_tokens_details.reasoning_tokens`` and
``prompt_tokens_details.cached_tokens``), Anthropic-style
``usage.input_tokens``/``output_tokens``/``cache_read_input_tokens``, and the
OpenCode session shape ``tokens.input``/``output``/``reasoning``/``cache.read``.
Bodies may be one JSON object, a JSON-lines log or an SSE ``data:`` stream; each
is scanned for the last object that carries usage.

Only the token fields are strict: a selected token field that is not a
non-negative integer marks the usage block malformed (the response is then
unverified with the reason, never a silent zero). A cost field that is not a
number is simply treated as not reported, since a verified token count is worth
more than a junk cost column.
"""
from __future__ import annotations

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

__all__ = [
    "MeterReading",
    "ProviderUsage",
    "cross_check_budget",
    "estimated_reading",
    "parse_provider_response",
    "parse_provider_usage",
    "unmetered_budget",
]

#: Sources whose numbers came from the provider itself.
_VERIFIED_SOURCES = frozenset({"provider-log", "provider-usage"})

_PROMPT_FIELDS = ("prompt_tokens", "input_tokens", "input")
_COMPLETION_FIELDS = ("completion_tokens", "output_tokens", "output")
_REASONING_FIELDS = (
    "reasoning_tokens",
    "completion_tokens_details.reasoning_tokens",
    "output_tokens_details.reasoning_tokens",
    "reasoning",
)
_CACHED_FIELDS = (
    "cached_tokens",
    "prompt_tokens_details.cached_tokens",
    "cache_read_input_tokens",
    "cached_input_tokens",
    "cache.read",
)
_TOTAL_FIELDS = ("total_tokens", "total")
_COST_FIELDS = ("cost", "total_cost", "cost_usd", "total_cost_usd")
_MODEL_FIELDS = ("model", "modelID", "model_id", "model_name")
_FLAT_TOKEN_FIELDS = (
    "prompt_tokens",
    "completion_tokens",
    "input_tokens",
    "output_tokens",
    "total_tokens",
)

_MISSING: Any = object()


@dataclass
class MeterReading:
    """One source's numbers plus where they came from.

    ``source`` names the provenance: ``provider-usage`` (parsed out of a
    provider response's own usage block), ``provider-log`` (a flat
    ``tokens``/``usd`` line from a log the operator supplied) or ``estimate``
    (computed from a price table). Only the first two are verified.
    """

    tokens: int
    usd: float
    source: str = "provider-log"
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    reasoning_tokens: int | None = None
    cached_tokens: int | None = None
    total_tokens: int | None = None
    model: str | None = None
    usd_source: str = "provider-reported"
    reason: str | None = None

    @property
    def verified(self) -> bool:
        """True only for numbers the provider itself reported."""
        return self.source in _VERIFIED_SOURCES and self.reason is None


@dataclass(frozen=True)
class ProviderUsage:
    """Outcome of parsing one provider response (or stream) for usage.

    ``reading`` is ``None`` when the response carried no usage block or a
    malformed one; ``reason`` then says which, so a budget record can carry it
    verbatim instead of a zero.
    """

    reading: MeterReading | None
    reason: str | None = None

    @property
    def verified(self) -> bool:
        return self.reading is not None and self.reading.verified


class _MalformedUsage(ValueError):
    """A usage field was present but unusable."""


def _is_number(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _get_path(source: Any, path: str) -> Any:
    value = source
    for part in path.split("."):
        if not isinstance(value, Mapping) or part not in value:
            return _MISSING
        value = value[part]
    return value


def _pick_int(source: Mapping[str, Any], paths: tuple[str, ...]) -> int | None:
    for path in paths:
        value = _get_path(source, path)
        if value is _MISSING:
            continue
        if isinstance(value, bool) or not isinstance(value, int):
            raise _MalformedUsage(f"{path}: expected a non-negative int, got {value!r}")
        if value < 0:
            raise _MalformedUsage(f"{path}: expected a non-negative int, got {value}")
        return int(value)
    return None


def _pick_float(source: Mapping[str, Any], paths: tuple[str, ...]) -> float | None:
    """First numeric, non-negative candidate; junk is treated as absent."""
    for path in paths:
        value = _get_path(source, path)
        if value is _MISSING:
            continue
        if isinstance(value, bool) or not _is_number(value) or value < 0:
            continue
        return float(value)
    return None


def _pick_model(source: Mapping[str, Any]) -> str | None:
    for path in _MODEL_FIELDS:
        value = _get_path(source, path)
        if isinstance(value, str) and value.strip():
            return value
    return None


def _json_objects(payload: Any) -> list[Any]:
    """Every JSON object in ``payload``: a body, a JSON-lines log or SSE."""
    if isinstance(payload, Mapping):
        return [payload]
    if isinstance(payload, (bytes, bytearray)):
        payload = payload.decode("utf-8", "replace")
    if not isinstance(payload, str):
        raise TypeError(
            f"payload: expected str, bytes or mapping, got {type(payload).__name__}"
        )
    text = payload.strip()
    if not text:
        return []
    try:
        return [json.loads(text)]
    except ValueError:
        pass
    objects: list[Any] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(":") or stripped.startswith("event:"):
            continue
        if stripped.startswith("data:"):
            stripped = stripped[5:].strip()
        if not stripped or stripped == "[DONE]":
            continue
        try:
            objects.append(json.loads(stripped))
        except ValueError:
            continue
    return objects


def _usage_view(obj: Mapping[str, Any]) -> tuple[Mapping[str, Any] | None, str]:
    """Locate the usage mapping in one response object.

    Returns ``(mapping, marker)`` with marker ``present``, ``empty``,
    ``malformed`` or ``absent``. Nested containers win over flat top-level
    counts, so a response is read the same way whichever wrapper it uses.
    """
    for key in ("usage", "token_usage", "tokens"):
        value = obj.get(key, _MISSING)
        if isinstance(value, Mapping):
            return (value, "present") if value else (None, "empty")
        if value is _MISSING or value is None:
            continue
        return None, "malformed"
    if any(field in obj for field in _FLAT_TOKEN_FIELDS):
        return obj, "present"
    return None, "absent"


def _reading_from(view: Mapping[str, Any], obj: Mapping[str, Any]) -> ProviderUsage:
    try:
        prompt = _pick_int(view, _PROMPT_FIELDS)
        completion = _pick_int(view, _COMPLETION_FIELDS)
        reasoning = _pick_int(view, _REASONING_FIELDS)
        cached = _pick_int(view, _CACHED_FIELDS)
        total = _pick_int(view, _TOTAL_FIELDS)
    except _MalformedUsage as exc:
        return ProviderUsage(None, f"provider usage block malformed: {exc}")
    if prompt is None and completion is None and total is None:
        return ProviderUsage(None, "provider usage block carried no token counts")
    if total is None:
        total = (prompt or 0) + (completion or 0)
    cost = _pick_float(view, _COST_FIELDS)
    if cost is None:
        cost = _pick_float(obj, _COST_FIELDS)
    model = _pick_model(obj) or _pick_model(view)
    return ProviderUsage(
        MeterReading(
            tokens=total,
            usd=cost if cost is not None else 0.0,
            source="provider-usage",
            prompt_tokens=prompt,
            completion_tokens=completion,
            reasoning_tokens=reasoning,
            cached_tokens=cached,
            total_tokens=total,
            model=model,
            usd_source="provider-reported" if cost is not None else "not-reported",
        )
    )


def parse_provider_response(payload: Any) -> ProviderUsage:
    """Parse one provider response for its own usage report.

    ``payload`` is a JSON object, a JSON-lines log, an SSE ``data:`` stream, or
    the raw ``str``/``bytes`` of any of those. The last object that carries a
    usage block wins (streams put usage on the final chunk). When nothing
    usable is found, ``ProviderUsage.reading`` is ``None`` and ``reason`` says
    whether the block was absent, empty or malformed -- never a zero.
    """
    objects = _json_objects(payload)
    if not objects:
        return ProviderUsage(None, "no JSON in provider response")
    empty_seen = False
    for obj in reversed(objects):
        if not isinstance(obj, Mapping):
            continue
        view, marker = _usage_view(obj)
        if marker == "empty":
            empty_seen = True
            continue
        if marker == "malformed":
            return ProviderUsage(None, "provider usage block is not an object")
        if view is None:
            continue
        return _reading_from(view, obj)
    if empty_seen:
        return ProviderUsage(None, "provider usage block carried no token counts")
    return ProviderUsage(None, "provider returned no usage block")


def parse_provider_usage(text: str) -> MeterReading | None:
    """Return the last JSON line in ``text`` with numeric tokens/usd.

    Lines that are not JSON objects, or that lack a numeric ``tokens``
    and/or ``usd`` field, are skipped. A missing field defaults to 0.
    Returns ``None`` when no such line exists. This is the legacy flat-log
    reader; :func:`parse_provider_response` reads a provider response body.
    """
    if not text:
        return None
    for line in reversed(text.splitlines()):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            obj = json.loads(stripped)
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue
        has_tokens = "tokens" in obj and _is_number(obj["tokens"])
        has_usd = "usd" in obj and _is_number(obj["usd"])
        if not (has_tokens or has_usd):
            continue
        return MeterReading(
            tokens=int(obj["tokens"]) if has_tokens else 0,
            usd=float(obj["usd"]) if has_usd else 0.0,
            source="provider-log",
            usd_source="provider-reported" if has_usd else "not-reported",
        )
    return None


def estimated_reading(
    tokens: int,
    usd: float,
    *,
    model: str | None = None,
    basis: str = "price table",
) -> MeterReading:
    """A price-table estimate: our arithmetic, not the provider's report.

    Never ``meter_verified``, so a run that could not read provider usage still
    reports a number a reader can discount.
    """
    return MeterReading(
        tokens=int(tokens),
        usd=float(usd),
        source="estimate",
        total_tokens=int(tokens),
        model=model,
        usd_source="estimated",
        reason=f"estimated from {basis}; provider returned no usage",
    )


def _discrepancy_pct(worker_tokens: int, provider_tokens: int) -> float:
    if worker_tokens == 0:
        return 0.0 if provider_tokens == 0 else 100.0
    return abs(provider_tokens - worker_tokens) / worker_tokens * 100.0


def _provider_reading(
    provider: MeterReading | ProviderUsage | None,
) -> tuple[MeterReading | None, str | None]:
    if provider is None:
        return None, "provider returned no usage block"
    if isinstance(provider, ProviderUsage):
        return provider.reading, provider.reason
    if isinstance(provider, MeterReading):
        return provider, provider.reason
    raise TypeError(
        f"provider: expected MeterReading, ProviderUsage or None, got {type(provider).__name__}"
    )


def cross_check_budget(
    worker_tokens: int,
    worker_usd: float,
    provider: MeterReading | ProviderUsage | None,
) -> dict:
    """Build the budget ledger fields for one run.

    ``provider`` is a parsed provider usage report (:class:`ProviderUsage` from
    :func:`parse_provider_response`), a :class:`MeterReading`, or ``None``.

    * Verified provider reading: its numbers are reported
      (``token_source="provider-metered"``) with ``meter_verified: true``, the
      token detail it carried, and ``claim_match``/``discrepancy_pct`` for the
      worker's claim. Provider numbers win even when the claim disagrees.
    * Unverified input (no usage block, a malformed one, or an estimate): the
      claim is reported as ``worker-self-reported`` (or the estimate as
      ``estimated``) with ``meter_verified: false`` and ``meter_reason``
      explaining why nothing was measured.
    """
    reading, reason = _provider_reading(provider)
    if reading is None:
        return {
            "tokens": worker_tokens,
            "usd": worker_usd,
            "token_source": "worker-self-reported",
            "meter_verified": False,
            "meter_reason": reason or "provider returned no usage block",
            "usd_source": "worker-self-reported",
            "claim_tokens": worker_tokens,
            "claim_usd": worker_usd,
            "claim_match": None,
            "discrepancy_pct": None,
            "model": None,
        }
    if not reading.verified:
        return {
            "tokens": reading.tokens,
            "usd": reading.usd,
            "token_source": (
                "estimated" if reading.source == "estimate" else f"unverified-{reading.source}"
            ),
            "meter_verified": False,
            "meter_reason": reading.reason or f"unverified source: {reading.source}",
            "usd_source": reading.usd_source,
            "claim_tokens": worker_tokens,
            "claim_usd": worker_usd,
            "claim_match": None,
            "discrepancy_pct": None,
            "model": reading.model,
        }
    discrepancy_pct = _discrepancy_pct(worker_tokens, reading.tokens)
    return {
        "tokens": reading.tokens,
        "usd": reading.usd,
        "token_source": "provider-metered",
        "meter_verified": True,
        "meter_reason": None,
        "usd_source": reading.usd_source,
        "claim_tokens": worker_tokens,
        "claim_usd": worker_usd,
        "claim_match": discrepancy_pct <= 1.0,
        "discrepancy_pct": discrepancy_pct,
        "model": reading.model,
        "prompt_tokens": reading.prompt_tokens,
        "completion_tokens": reading.completion_tokens,
        "reasoning_tokens": reading.reasoning_tokens,
        "cached_tokens": reading.cached_tokens,
        "total_tokens": reading.total_tokens,
    }


def unmetered_budget(
    reason: str,
    *,
    worker_tokens: int = 0,
    worker_usd: float = 0.0,
) -> dict:
    """Budget ledger fields for a run where no provider was called at all.

    A deterministic CPU worker spends no tokens; that is a real zero, but it is
    an unmeasured one, so the record says ``meter_verified: false`` and names
    the reason rather than passing for a metered free run.
    """
    return cross_check_budget(
        worker_tokens, worker_usd, ProviderUsage(None, reason)
    )
