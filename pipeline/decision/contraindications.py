"""What the documents say about contraindications, kept in three separate states:
a contraindication is documented, the document explicitly says there is none, or the
document does not address the subject. "Nothing found" is never read as "none found".

A documented contraindication only matters for the request when it concerns the
requested procedure or a component of it; the model reads each one against the
procedure (decision/prompts) and code applies the verdict (decision/criteria.py)."""

from __future__ import annotations

from pipeline.schemas.decision import (
    DOCUMENTED,
    EXPLICITLY_NONE,
    NOT_ADDRESSED,
    UNCLEAR,
)
from pipeline.schemas.facts import DocumentFacts

# Written statements of suitability that already exist as flags in the schemas count as
# an explicit "no contraindication" too.
EXPLICIT_NONE_FLAGS = (
    'suitable_for_invasive_procedures',
    'suitable_for_bronchoscopy',
    'no_coagulopathy',
)
NOT_SPECIFIED = 'not specified'
NO_VERDICT = 'The model returned no judgment for this statement.'


def document_state(facts: dict) -> str:
    """Documented wins over an explicit "none": the two can concern different procedures."""
    if facts.get('contraindications'):
        state = DOCUMENTED
    elif facts.get('no_contraindication_statements') or any(
        facts.get(flag) is True for flag in EXPLICIT_NONE_FLAGS
    ):
        state = EXPLICITLY_NONE
    else:
        state = NOT_ADDRESSED
    return state


def states_by_document(results: list[DocumentFacts]) -> dict[int, str]:
    states = {result.doc_id: document_state(result.facts) for result in results}
    return states


def case_state(states: dict[int, str]) -> str:
    """The strongest state any document reaches."""
    present = set(states.values())
    if DOCUMENTED in present:
        state = DOCUMENTED
    elif EXPLICITLY_NONE in present:
        state = EXPLICITLY_NONE
    else:
        state = NOT_ADDRESSED
    return state


def documented_statements(results: list[DocumentFacts]) -> list[dict]:
    """Every documented contraindication, with an id the model answers by."""
    statements = []
    for result in results:
        for number, item in enumerate(result.facts.get('contraindications') or [], start=1):
            statements.append(
                {
                    'id': f'doc{result.doc_id}.contraindication{number}',
                    'doc': result.doc_id,
                    'quote': item['quote'],
                    'procedure': item.get('procedure') or NOT_SPECIFIED,
                    'condition': item.get('condition'),
                }
            )
    return statements


def explicit_none_statements(results: list[DocumentFacts]) -> list[dict]:
    """Every explicit "no contraindication" statement the extraction recorded."""
    statements = []
    for result in results:
        for item in result.facts.get('no_contraindication_statements') or []:
            statements.append(
                {
                    'doc': result.doc_id,
                    'quote': item['quote'],
                    'procedure': item.get('procedure') or NOT_SPECIFIED,
                    'condition': item.get('condition'),
                }
            )
    return statements


def verdicts_by_id(statements: list[dict], links: list[dict] | None) -> dict[str, dict]:
    """The model's verdict for each statement. A statement it did not answer is UNCLEAR,
    never "does not apply"."""
    given = {link['id']: link for link in links or []}
    silent = {'verdict': UNCLEAR, 'reason': NO_VERDICT}
    verdicts = {s['id']: given.get(s['id'], silent) for s in statements}
    return verdicts


def contraindication_report(results: list[DocumentFacts], links: list[dict] | None) -> dict:
    """The three states plus every documented statement with the model's verdict, for the
    final output."""
    states = states_by_document(results)
    statements = documented_statements(results)
    verdicts = verdicts_by_id(statements, links)
    report = {
        'state': case_state(states),
        'by_document': {str(doc): state for doc, state in states.items()},
        'documented': [
            {
                **s,
                'applies_to_requested_procedure': verdicts[s['id']]['verdict'],
                'reason': verdicts[s['id']]['reason'],
            }
            for s in statements
        ],
        'explicit_none': explicit_none_statements(results),
    }
    return report
