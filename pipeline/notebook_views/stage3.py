"""How the notebook shows stage 3: the data gate, the cross-document comparison,
the required fields and the merged record with its provenance."""

from __future__ import annotations

import json

import pandas as pd

from pipeline.config.merge_check import REQUIRED_FIELDS
from pipeline.merge_check.limitations import derive_limitations
from pipeline.schemas.merge import CRITICAL, MergeResult

GOOD = 'background:#d4edda'
WARN = 'background:#fff3cd'
BAD = 'background:#f8d7da'


def limitations_markdown(merge: MergeResult) -> str:
    """The limits that follow from the documents supplied, one bullet each."""
    limitations = derive_limitations(merge)
    text = '\n'.join(f'- {item}' for item in limitations) if limitations else 'None.'
    return text


def gate_passes(merge: MergeResult) -> bool:
    passes = not merge.critical_contradictions and not merge.missing_required
    return passes


def gate_html(merge: MergeResult) -> str:
    colour = '#d4edda' if gate_passes(merge) else '#f8d7da'
    verdict = 'PASS' if gate_passes(merge) else 'MANUAL_REVIEW'
    html = (
        f'<div style="padding:10px;border-radius:6px;background:{colour}">'
        f'<b>Data gate: {verdict}</b> — {len(merge.critical_contradictions)} critical '
        f'contradiction(s), {len(merge.minor_contradictions)} minor, '
        f'{len(merge.missing_required)} missing required field(s)</div>'
    )
    return html


def _status(consistent: bool, severity: str) -> str:
    if consistent:
        return '✅ consistent'
    return '❌ CONTRADICTION' if severity == CRITICAL else '⚠️ differs (minor)'


def _status_colour(value: str) -> str:
    colour = BAD if '❌' in value else WARN if '⚠️' in value else GOOD if '✅' in value else ''
    return colour


def comparison_table(merge: MergeResult):
    rows = []
    for c in merge.comparisons:
        row = {'field': c.field, 'severity': c.severity, 'status': _status(c.consistent, c.severity)}
        row.update({f'doc {d}': c.values.get(d, '') for d in range(1, 6)})
        rows.append(row)
    table = pd.DataFrame(rows).set_index('field')
    styled = table.style.map(_status_colour, subset=['status']).set_properties(
        **{'text-align': 'left'}
    )
    return styled


def difference_notes(merge: MergeResult) -> list[str]:
    notes = [
        f'**{c.field}** — {c.note}'
        for c in merge.critical_contradictions + merge.minor_contradictions
        if c.note
    ]
    return notes


def required_table(merge: MergeResult):
    rows = [
        {
            'field': field,
            'present': field in merge.merged,
            'value': str(merge.value(field, ''))[:80],
            'from doc': merge.merged[field].source_doc if field in merge.merged else None,
        }
        for field in REQUIRED_FIELDS
    ]
    table = pd.DataFrame(rows).set_index('field')
    styled = table.style.map(
        lambda v: GOOD if v is True else BAD if v is False else '', subset=['present']
    )
    return styled


def merged_table(merge: MergeResult):
    rows = [
        {
            'field': field,
            'value': json.dumps(m.value, ensure_ascii=False)
            if isinstance(m.value, (list, dict))
            else m.value,
            'source_doc': m.source_doc,
            'also_in': m.also_in,
        }
        for field, m in merge.merged.items()
    ]
    table = pd.DataFrame(rows).set_index('field')
    styled = table.style.set_properties(**{'text-align': 'left', 'white-space': 'pre-wrap'})
    return styled
