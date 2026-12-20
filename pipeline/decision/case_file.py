"""The compact, source-tagged input of the decision call."""

from __future__ import annotations

import json

from pipeline.schemas.facts import DocumentFacts
from pipeline.schemas.merge import MergeResult

from .contraindications import (
    case_state,
    documented_statements,
    explicit_none_statements,
    states_by_document,
)

# Identifiers the decision does not need are kept out of the call.
LEFT_OUT = ('mrn', 'case_tracking_number', 'requesting_practice')
# Statements from single documents that bear on the criteria.
EVIDENCE_FIELDS = (
    'tissue_sampling_recommended',
    'tissue_sampling_evidence',
    'suitable_for_invasive_procedures',
    'suitable_for_bronchoscopy',
    'suitability_evidence',
    'labs_summary',
    'abnormal_results',
)


def contraindication_review(results: list[DocumentFacts]) -> dict:
    """What the documents say about contraindications, in three separate states, with the
    documented ones numbered for the model to read against the requested procedure."""
    states = states_by_document(results)
    review = {
        'state': case_state(states),
        'by_document': {str(doc): state for doc, state in states.items()},
        'documented': documented_statements(results),
        'explicit_none': explicit_none_statements(results),
    }
    return review


def build_case_file(results: list[DocumentFacts], merge: MergeResult, decided_by_code: dict) -> dict:
    """`decided_by_code` holds only the criteria already settled before the model is
    asked; the contraindication criterion is decided after, from the model's verdicts."""
    facts = {
        field: {'value': merged.value, 'doc': merged.source_doc}
        for field, merged in merge.merged.items()
        if field not in LEFT_OUT
    }
    evidence = {}
    for result in results:
        for field in EVIDENCE_FIELDS:
            value = result.facts.get(field)
            if value is not None:
                evidence[f'doc{result.doc_id}.{field}'] = value
    gate = {
        'critical_contradictions': [c.field for c in merge.critical_contradictions],
        'minor_contradictions': [c.field for c in merge.minor_contradictions],
        'missing_required': merge.missing_required,
    }
    case_file = {
        'facts': facts,
        'evidence': evidence,
        'data_gate': gate,
        'criteria_decided_by_code': decided_by_code,
        'contraindication_review': contraindication_review(results),
    }
    return case_file


def case_file_text(case_file: dict) -> str:
    text = json.dumps(case_file, indent=1, ensure_ascii=False)
    return text
