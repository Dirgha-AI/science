"""Yash/PopVax-pattern showcase: open personalized-medicine research, full loop.

Demonstrates the complete Science/Labs story on a public, consented,
open-research exemplar (PopVax's personalized mRNA vaccine project for
Yash, developed in the open with versioned designs and community review):

    public sources -> hash-archived corpus -> cited synthesis (verifier-gated)
    -> hypothesis queue -> simulated campaign -> signed receipt -> report

Guardrails: this uses ONLY short public project-description facts as
fixture records (URLs + design summary published by the project). No raw
sequencing data (the project's BAM/FASTQ files) is fetched or used, no
clinical advice is produced, and PopVax is credited as the source project.
The synthesizer here is a fake for offline determinism; the live path is
the same loop with the SubQ transport (proven separately at 1.5M tokens).
"""

from __future__ import annotations

import hashlib
from typing import Any

from .campaign import Measurement, run_campaign
from .deepresearch import DeepResearchLoop, FakeConnector, SourceRecord
from .hypotheses import HypothesisQueue

SOURCES = [
    SourceRecord(
        url="https://github.com/popvax/yash",
        title="popvax/yash — personalized mRNA cancer vaccine, made in the open",
        text=(
            "PopVax developed a personalized cancer vaccine for Yash at the RNA Foundry "
            "and shared tumour sequencing data and vaccine designs openly so other "
            "researchers could audit and help refine the work. Contributions closed "
            "in December 2026 as the project moved toward manufacturing, and the "
            "repository remains public as an open reference for transparency and verification."
        ),
    ),
    SourceRecord(
        url="https://github.com/popvax/yash/tree/main/designs/design-4",
        title="Lead candidate design-4",
        text=(
            "The lead candidate design-4 encodes a protein of 673 amino acids with "
            "22 antigen regions and linkers between a 5 prime UTR and stop codons, "
            "followed by a 3 prime UTR and PolyA tail, using SEC and MITD elements."
        ),
    ),
    SourceRecord(
        url="https://rnafoundry.com/yash/",
        title="A vaccine for Yash — RNA Foundry",
        text=(
            "The RNA Foundry shared the patient's tumour DNA, tumour RNA and "
            "matched normal DNA together with vaccine designs, inviting external "
            "experts to review the design and contribute analyses and pull requests."
        ),
    ),
]


def _fake_synthesizer(prompt: str, records: list) -> str:
    import json

    first = records[0]
    quote = " ".join(first.text.split())[:180].rsplit(" ", 1)[0]
    payload = {
        "case_summary": "Open personalized-vaccine project reviewed end-to-end through the Labs loop.",
        "explanations": [{"explanation_id": "ex-1", "label": "Open design iteration", "rationale": "Versioned designs with community review."}],
        "evidence_items": [
            {
                "evidence_id": "ev-1",
                "explanation_id": "ex-1",
                "paper_id": first.paper_id,
                "record_id": first.record_id,
                "section": first.section,
                "stance": "supports",
                "study_type": "other",
                "claim_supported": "The project developed the vaccine openly for external audit.",
                "quote": quote,
            }
        ],
        "cross_document_conflicts": [],
        "dossier_conflicts": [],
        "gaps": [{"topic": "Manufacturing outcome (outside public design record)"}],
        "clinician_questions": [],
        "research_plan": [],
        "model_synthesis_claims": [],
        "safety": {
            "is_diagnosis": False,
            "treatment_recommendation": False,
            "dose_recommendation": False,
            "requires_clinician_review": True,
        },
    }
    return json.dumps(payload)


def run_yash_showcase() -> dict[str, Any]:
    connector = FakeConnector({"personalized mRNA cancer vaccine open design": SOURCES})
    loop = DeepResearchLoop(connector, synthesizer=_fake_synthesizer)
    research = loop.run(
        "personalized mRNA cancer vaccine open design",
        subquestions=["personalized mRNA cancer vaccine open design"],
    )

    queue = HypothesisQueue()
    for gap in research["evidence_map"].get("gaps", []) if research["evidence_map"] else []:
        queue.add(gap.get("topic", "unknown gap"), source_run_id="yash-showcase")
    queue.add(
        "Do versioned open designs improve external audit catch-rate vs closed pipelines?",
        source_run_id="yash-showcase",
        support_refs=[s["sha256"][:12] for s in research["archived_sources"]],
    )
    ranked = queue.rank()

    def instrument(sample: dict[str, Any]) -> Measurement:
        jitter = (int(hashlib.sha256(sample["hypothesis_id"].encode()).hexdigest()[:6], 16) % 1000) / 1000.0
        return Measurement(sample_id=sample["hypothesis_id"], value=round(sample["x"] * 0.9 + jitter * 0.1, 6), unit="sim-score")

    order = iter(ranked)
    campaign = run_campaign(
        "yash-showcase-campaign",
        proposer=lambda step, hist: {"hypothesis_id": (h := next(order)).id, "x": round(h.novelty_score, 6)},
        instrument=instrument,
        max_experiments=len(ranked),
    )

    receipt_verified = None
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        from .receipts import sign_receipt, verify_receipt

        key = Ed25519PrivateKey.from_private_bytes(b"\x07" * 32)
        receipt = sign_receipt(
            {"campaign_id": campaign.campaign_id, "best_sample": campaign.best_sample,
             "archived": [s["sha256"] for s in research["archived_sources"]]},
            key,
        )
        receipt_verified = verify_receipt(receipt)
    except ImportError:
        receipt_verified = None

    return {
        "status": research["status"],
        "verify_passed": bool(research["verify_report"] and research["verify_report"]["passed"]),
        "archived_sources": len(research["archived_sources"]),
        "hypotheses_ranked": [h.id for h in ranked],
        "campaign_best_sample": campaign.best_sample,
        "campaign_steps": len(campaign.steps),
        "receipt_verified": receipt_verified,
        "sources": [s.url for s in SOURCES],
    }
