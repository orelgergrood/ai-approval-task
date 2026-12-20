"""How the notebook shows stage 4: the verdict, the decision trace, the result
against the expected output in the task, and the full JSON."""

from __future__ import annotations

import json

import pandas as pd

from pipeline.schemas.decision import APPROVE, DecisionResult

GOOD = 'background:#d4edda'
WARN = 'background:#fff3cd'
BAD = 'background:#f8d7da'

# Fields the model words freely: a different sentence is not a wrong answer.
WORDING_FIELDS = ('finding', 'reason')
MISSING = '(missing)'


def flatten(record: dict, prefix: str = '') -> dict:
    """{'a': {'b': 1}} -> {'a.b': 1}; lists stay whole."""
    flat = {}
    for key, value in record.items():
        path = f'{prefix}{key}'
        if isinstance(value, dict):
            flat.update(flatten(value, f'{path}.'))
        else:
            flat[path] = value
    return flat


def dig(record: dict, path: str):
    value = record
    for key in path.split('.'):
        if not isinstance(value, dict) or key not in value:
            return MISSING
        value = value[key]
    return value


def status_html(final: dict) -> str:
    recommendation = final['recommendation']
    colour = '#d4edda' if recommendation['status'] == APPROVE else '#fff3cd'
    html = (
        f'<div style="padding:14px;border-radius:6px;font-size:18px;background:{colour}">'
        f'<b>{recommendation["status"]}</b><br>'
        f'<span style="font-size:14px">{recommendation["reason"]}</span></div>'
    )
    return html


def _result_colour(value: str) -> str:
    colour = GOOD if value.startswith('✅') else BAD if value.startswith('❌') else ''
    return colour


def trace_table(final: dict):
    """Every condition that feeds the rule, with its result and evidence."""
    rows = [
        {
            'condition': name,
            'result': '✅ met' if c['met'] else '❌ not met',
            'judged by': c.get('judged_by', ''),
            'evidence': c['evidence'],
        }
        for name, c in final['criteria'].items()
    ]
    quality = final['data_quality']
    critical = quality['critical_contradictions']
    minor = ', '.join(c['field'] for c in quality['minor_contradictions'])
    missing = quality['missing_required']
    rows.append(
        {
            'condition': 'no critical contradiction (code)',
            'result': '✅' if not critical else '❌ ' + ', '.join(critical),
            'evidence': f'minor differences, reported only: {minor or "none"}',
        }
    )
    rows.append(
        {
            'condition': 'no required field missing (code)',
            'result': '✅' if not missing else '❌ ' + ', '.join(missing),
            'evidence': '',
        }
    )
    table = pd.DataFrame(rows).set_index('condition')
    styled = table.style.map(_result_colour, subset=['result']).set_properties(
        **{'text-align': 'left'}
    )
    return styled


def expected_comparison(final: dict, expected_record: dict):
    """The required fields against the expected record (the task's sample answer)."""
    rows = []
    for path, expected in flatten(expected_record).items():
        actual = dig(final, path)
        same = str(actual).casefold() == str(expected).casefold()
        wording = path.split('.')[-1] in WORDING_FIELDS
        match = '✅' if same else '≈ wording' if wording else '❌'
        rows.append({'field': path, 'expected (task)': expected, 'actual': actual, 'match': match})
    table = pd.DataFrame(rows).set_index('field')
    styled = table.style.map(
        lambda v: GOOD if v == '✅' else WARN if '≈' in str(v) else BAD if v == '❌' else '',
        subset=['match'],
    ).set_properties(**{'text-align': 'left'})
    return styled


def reasons_text(final: dict, expected_record: dict) -> str:
    text = (
        f'Expected reason (task):\n  {dig(expected_record, "recommendation.reason")}\n\n'
        f'Actual reason:\n  {final["recommendation"]["reason"]}'
    )
    return text


def json_markdown(record: dict) -> str:
    body = json.dumps(record, indent=2, ensure_ascii=False)
    markdown = f'```json\n{body}\n```'
    return markdown


def usage_line(result: DecisionResult) -> str:
    line = (
        f'decision call: {result.input_tokens} in / {result.output_tokens} out tokens, '
        f'{result.latency_s}s'
    )
    return line
