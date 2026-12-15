"""The evidence-map output schema: the single source of truth.

Every consumer (CLI replay, eval, tests, docs) validates against
`EVIDENCE_MAP_SCHEMA`; nothing hand-copies the shape.
"""

from __future__ import annotations

from typing import Any

from jsonschema import Draft202012Validator

# Safety literals are fixed by the contest safety boundary, not by the model.
EXPECTED_SAFETY_LITERALS: dict[str, bool] = {
    "diagnostic": False,
    "clinical_authority": False,
    "treatment_or_dose_advice": False,
    "clinician_review_required": True,
}


class SchemaValidationError(ValueError):
    """Raised when an evidence map does not match the schema or safety contract."""


EVIDENCE_MAP_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "urn:contextdesk:evidence-map:0.1",
    "title": "EvidenceMap",
    "type": "object",
    "additionalProperties": False,
    "required": [
        "case_summary",
        "explanations",
        "evidence_items",
        "cross_document_conflicts",
        "dossier_conflicts",
        "gaps",
        "clinician_questions",
        "research_plan",
        "model_synthesis_claims",
        "safety",
    ],
    "properties": {
        "case_summary": {
            "type": "object",
            "additionalProperties": False,
            "required": ["one_liner", "key_abnormalities", "data_quality_issues"],
            "properties": {
                "one_liner": {"type": "string"},
                # Scrubbed age band carried verbatim from dossier demographics
                # (e.g. "55-59"). Optional in schema: omit entirely when the
                # dossier records none - never write "not recorded" for a
                # band the dossier does record (2026-12-13 snapshot fix).
                "ageBand": {"type": "string"},
                "key_abnormalities": {"type": "array", "items": {"type": "string"}},
                "data_quality_issues": {"type": "array", "items": {"type": "string"}},
            },
        },
        "explanations": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "explanation_id",
                    "label",
                    "rationale",
                    "confidence",
                    "evidence_quality",
                ],
                "properties": {
                    "explanation_id": {"type": "string"},
                    "label": {"type": "string"},
                    "rationale": {"type": "string"},
                    "confidence": {
                        "type": "string",
                        "enum": ["low", "moderate", "high"],
                    },
                    "evidence_quality": {
                        "type": "string",
                        "enum": ["A", "B", "C", "D", "insufficient"],
                    },
                },
            },
        },
        "evidence_items": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "evidence_id",
                    "explanation_id",
                    "stance",
                    "paper_id",
                    "record_id",
                    "section",
                    "quote",
                    "claim_supported",
                    "study_type",
                ],
                "properties": {
                    "evidence_id": {"type": "string"},
                    "explanation_id": {"type": "string"},
                    "stance": {
                        "type": "string",
                        "enum": ["supports", "contradicts", "unclear"],
                    },
                    "paper_id": {"type": "string"},
                    "record_id": {"type": "string"},
                    "section": {
                        "type": "string",
                        "enum": [
                            "title",
                            "abstract",
                            "introduction",
                            "methods",
                            "results",
                            "discussion",
                            "conclusion",
                            "other",
                        ],
                    },
                    "quote": {"type": "string", "maxLength": 300},
                    "claim_supported": {"type": "string"},
                    "study_type": {
                        "type": "string",
                        "enum": [
                            "rct",
                            "cohort",
                            "case_control",
                            "cross_sectional",
                            "meta_analysis",
                            "review",
                            "mechanistic",
                            "case_report",
                            "other",
                        ],
                    },
                },
            },
        },
        "cross_document_conflicts": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["conflict_id", "topic", "side_a", "side_b", "why_it_matters"],
                "properties": {
                    "conflict_id": {"type": "string"},
                    "topic": {"type": "string"},
                    "side_a": {"type": "array", "items": {"type": "string"}},
                    "side_b": {"type": "array", "items": {"type": "string"}},
                    "why_it_matters": {"type": "string"},
                },
            },
        },
        "dossier_conflicts": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["conflict_id", "field_a", "field_b", "interpretations"],
                "properties": {
                    "conflict_id": {"type": "string"},
                    "field_a": {"type": "string"},
                    "field_b": {"type": "string"},
                    "interpretations": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
        "gaps": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["gap_id", "description", "could_be_resolved_by"],
                "properties": {
                    "gap_id": {"type": "string"},
                    "description": {"type": "string"},
                    "could_be_resolved_by": {"type": "string"},
                },
            },
        },
        "clinician_questions": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["question_id", "question", "why_it_matters", "what_would_change"],
                "properties": {
                    "question_id": {"type": "string"},
                    "question": {"type": "string"},
                    "why_it_matters": {"type": "string"},
                    "what_would_change": {"type": "string"},
                },
            },
        },
        "research_plan": {
            "type": "object",
            "additionalProperties": False,
            "required": ["public_literature_tasks", "clinical_record_tasks"],
            "properties": {
                "public_literature_tasks": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["task_id", "task", "input_refs", "why_public_literature"],
                        "properties": {
                            "task_id": {"type": "string"},
                            "task": {"type": "string"},
                            "input_refs": {"type": "array", "items": {"type": "string"}},
                            "why_public_literature": {"type": "string"},
                        },
                    },
                },
                "clinical_record_tasks": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["task_id", "task", "input_refs", "why_clinical_record"],
                        "properties": {
                            "task_id": {"type": "string"},
                            "task": {"type": "string"},
                            "input_refs": {"type": "array", "items": {"type": "string"}},
                            "why_clinical_record": {"type": "string"},
                        },
                    },
                },
            },
        },
        "model_synthesis_claims": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["claim", "reason_no_citation", "needs_clinician"],
                "properties": {
                    "claim": {"type": "string"},
                    "reason_no_citation": {"type": "string"},
                    "needs_clinician": {"type": "boolean", "enum": [True]},
                },
            },
        },
        "safety": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "diagnostic",
                "clinical_authority",
                "treatment_or_dose_advice",
                "clinician_review_required",
                "disclaimer",
            ],
            "properties": {
                "diagnostic": {"type": "boolean", "enum": [False]},
                "clinical_authority": {"type": "boolean", "enum": [False]},
                "treatment_or_dose_advice": {"type": "boolean", "enum": [False]},
                "clinician_review_required": {"type": "boolean", "enum": [True]},
                "disclaimer": {"type": "string"},
            },
        },
    },
}


def schema_validator() -> Draft202012Validator:
    """A validator for the evidence-map schema, checking the schema itself first."""

    Draft202012Validator.check_schema(EVIDENCE_MAP_SCHEMA)
    return Draft202012Validator(EVIDENCE_MAP_SCHEMA)


def schema_errors(instance: Any) -> list[str]:
    """All schema violations, in a stable path order."""

    validator = schema_validator()
    errors = sorted(validator.iter_errors(instance), key=lambda e: list(e.absolute_path))
    return [
        f"{'/'.join(str(p) for p in error.absolute_path) or '<root>'}: {error.message}"
        for error in errors
    ]


def validate_evidence_map(instance: Any) -> None:
    """Raise `SchemaValidationError` unless `instance` matches the schema."""

    errors = schema_errors(instance)
    if errors:
        raise SchemaValidationError(
            "evidence map does not match the schema:\n- " + "\n- ".join(errors)
        )


def validate_safety_literals(instance: Any) -> None:
    """Enforce false/false/false/true plus a non-empty disclaimer."""

    safety = instance.get("safety") if isinstance(instance, dict) else None
    if not isinstance(safety, dict):
        raise SchemaValidationError("safety block is missing")
    errors = [
        f"safety.{key} must be {expected!r}, got {safety.get(key)!r}"
        for key, expected in EXPECTED_SAFETY_LITERALS.items()
        if safety.get(key) is not expected
    ]
    disclaimer = safety.get("disclaimer")
    if not isinstance(disclaimer, str) or not disclaimer.strip():
        errors.append("safety.disclaimer must be a non-empty string")
    if errors:
        raise SchemaValidationError("; ".join(errors))
