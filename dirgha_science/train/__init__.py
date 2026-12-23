"""Dirgha Train — receipted fine-tuning.

A thin layer over Unsloth/TRL/PEFT that turns a fine-tune into a receipted
artifact: dataset audit (licence manifest, hashes, near-duplicate scan,
group-disjoint splits), agentic review protocol, eval gates, model card, cost
ledger and a signed run envelope that verifies offline with the same Ed25519
format Dirgha Science already uses.
"""
from __future__ import annotations

__version__ = "0.1.0"
