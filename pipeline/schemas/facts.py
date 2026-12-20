"""Stage 2's result: the facts one document states, with what the call cost."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DocumentFacts:
    doc_id: int
    title: str
    facts: dict
    input_tokens: int
    output_tokens: int
    latency_s: float
