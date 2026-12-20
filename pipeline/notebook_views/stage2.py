"""How the notebook shows stage 2: cost and completeness, grounding of the
values in the source text, and the field-by-document matrix."""

from __future__ import annotations

import json
import re

import pandas as pd

from pipeline.schemas.documents import ExtractedText
from pipeline.schemas.facts import DocumentFacts

GREY = 'background:#f0f0f0'


def squash(value) -> str:
    squashed = re.sub(r'\s+', ' ', str(value)).lower()
    return squashed


def document_text(text: ExtractedText, doc_id: int) -> str:
    joined = squash(' '.join(page.text for page in text.pages_of(doc_id)))
    return joined


def number_in_text(value, source: str) -> bool:
    forms = {str(value), f'{value:g}'}
    if float(value).is_integer():
        forms.add(str(int(value)))
    found = any(
        re.search(rf'(?<![\d.]){re.escape(form)}(?!\d)', source) for form in forms
    )
    return found


def run_summary(results: list[DocumentFacts]) -> pd.DataFrame:
    rows = []
    for result in results:
        nulls = sum(value is None for value in result.facts.values())
        rows.append(
            {
                'doc': result.doc_id,
                'title': result.title,
                'fields': len(result.facts),
                'filled': len(result.facts) - nulls,
                'null': nulls,
                'in_tokens': result.input_tokens,
                'out_tokens': result.output_tokens,
                'latency_s': result.latency_s,
            }
        )
    table = pd.DataFrame(rows).set_index('doc')
    return table


def grounding_issues(results: list[DocumentFacts], text: ExtractedText) -> pd.DataFrame:
    """Numbers absent from their source text (a unit conversion, or a slip) and
    quotes that are not verbatim."""
    issues = []
    for result in results:
        source = document_text(text, result.doc_id)
        for field, value in result.facts.items():
            if value is None or isinstance(value, bool):
                continue
            if isinstance(value, (int, float)) and not number_in_text(value, source):
                issues.append(
                    {'doc': result.doc_id, 'field': field, 'value': value,
                     'issue': 'number not found in the text (unit conversion?)'}
                )
            if field.endswith('_evidence') and squash(value).strip(' ".') not in source:
                issues.append(
                    {'doc': result.doc_id, 'field': field, 'value': str(value)[:90],
                     'issue': 'quote is not verbatim'}
                )
    table = pd.DataFrame(issues, columns=['doc', 'field', 'value', 'issue'])
    return table


def _cell(value):
    if value is None:
        return ''
    if isinstance(value, list):
        parts = [json.dumps(v, ensure_ascii=False) if isinstance(v, dict) else str(v) for v in value]
        return '; '.join(parts)
    return value


def field_matrix(results: list[DocumentFacts]):
    """Every field against every document; blank means "not stated there"."""
    fields = list(dict.fromkeys(field for r in results for field in r.facts))
    columns = {f'doc {r.doc_id}': {k: _cell(v) for k, v in r.facts.items()} for r in results}
    matrix = pd.DataFrame(columns).reindex(fields)
    matrix['#docs'] = (matrix != '').sum(axis=1)
    styled = matrix.style.map(lambda v: GREY if v == '' else '').set_properties(
        **{'text-align': 'left', 'white-space': 'pre-wrap'}
    )
    return styled
