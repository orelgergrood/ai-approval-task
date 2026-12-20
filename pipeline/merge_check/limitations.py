"""Limits of the evidence that follow from which documents the packet holds."""

from __future__ import annotations

from pipeline.config.merge_check import SUMMARIZED_REPORTS
from pipeline.schemas.merge import MergeResult


def derive_limitations(merge: MergeResult) -> list[str]:
    """One sentence per report that is only known from other documents' summaries."""
    limitations = []
    for rule in SUMMARIZED_REPORTS:
        found = [merge.merged[f] for f in rule['fields'] if f in merge.merged]
        sources = sorted({doc for m in found for doc in [m.source_doc, *m.also_in]})
        if sources and not set(sources) & set(rule['documents']):
            named = ', '.join(f'{doc:02d}' for doc in sources)
            limitations.append(
                f'The original {rule["report"]} report is not among the supplied documents; '
                f'its results come from the summaries in documents {named} and could not be '
                f'verified against the source report.'
            )
    return limitations
