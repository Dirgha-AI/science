"""Convergence block: a sweep's number is scoreable only once the sweep converged.

An evaluator that scores an iterative sweep reports the block next to its score::

    {"score": 0.94,
     "convergence": {"converged": true,
                     "criterion": "max|delta| <= 1e-6 over 3 iterations",
                     "iterations": 412,
                     "residual": 3.1e-07}}

``converged: false`` is a refusal, not a low score: the evaluator's number is
dropped and the run records ``unconverged-sweep`` instead of a score, so an
envelope can never carry a number its sweep cannot support. The block is
optional — an evaluator that scores a closed-form or one-shot result keeps the
pre-block contract (``{"score": ...}`` alone) and its runs stay valid.

Run schema: envelopes written before this block are ``dirgha.science.run/v1``
(implicit — the manifest had no schema field); envelopes that declare
``run_schema`` are ``/v2`` and may carry the block on ``sealed_evaluation``.
"""
from __future__ import annotations

import math

RUN_SCHEMA = "dirgha.science.run/v2"
RUN_SCHEMA_LEGACY = "dirgha.science.run/v1"
BLOCK_SCHEMA = "dirgha.science.convergence/v1"

REQUIRED_FIELDS = ("converged", "criterion", "iterations", "residual")

REFUSAL_UNCONVERGED_SWEEP = "unconverged-sweep"
REFUSAL_CONVERGENCE_BLOCK_INVALID = "convergence-block-invalid"


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_convergence_block(block: object) -> list[str]:
    """Structural errors in a convergence block (empty list = valid).

    Unknown extra members are allowed: the block is additive and open, like the
    evaluator's own JSON line.
    """
    if not isinstance(block, dict):
        return ["convergence must be an object"]
    errors: list[str] = []
    if not isinstance(block.get("converged"), bool):
        errors.append("convergence.converged must be a boolean")
    criterion = block.get("criterion")
    if not isinstance(criterion, str) or not criterion.strip():
        errors.append("convergence.criterion must be a non-empty string")
    iterations = block.get("iterations")
    if not _is_int(iterations) or iterations < 0:
        errors.append("convergence.iterations must be a non-negative integer")
    residual = block.get("residual")
    if isinstance(residual, bool) or not isinstance(residual, (int, float)):
        errors.append("convergence.residual must be a number")
    elif not math.isfinite(float(residual)):
        errors.append("convergence.residual must be finite")
    return errors


def refusal_reason(convergence: object) -> str | None:
    """Named refusal for a convergence block, or None when the score may stand."""
    if convergence is None:
        return None
    if validate_convergence_block(convergence):
        return REFUSAL_CONVERGENCE_BLOCK_INVALID
    if not convergence["converged"]:
        return REFUSAL_UNCONVERGED_SWEEP
    return None
