"""Stage 3 (code only): merge the documents' facts, compare the relevant fields
and list the required fields nobody states."""

from __future__ import annotations

from pipeline.config.merge_check import REQUIRED_FIELDS
from pipeline.schemas.facts import DocumentFacts
from pipeline.schemas.merge import MergeResult

from .compare import compare_fields
from .merge import facts_by_doc, merge_facts


def merge_and_check(results: list[DocumentFacts]) -> MergeResult:
    by_doc = facts_by_doc(results)
    merged = merge_facts(by_doc)
    comparisons = compare_fields(by_doc, merged)
    missing = [field for field in REQUIRED_FIELDS if field not in merged]
    result = MergeResult(merged, comparisons, missing)
    return result
