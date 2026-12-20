"""The APPROVE criteria that code decides from what the documents state, with no
threshold of its own. The other two criteria (suspicious nodule requiring workup;
procedure fits findings and patient) are the model's. The model's only part in the
contraindication criterion is to say whether each documented contraindication concerns
the requested procedure; code applies that verdict."""

from __future__ import annotations

from pipeline.schemas.decision import (
    DOCUMENTED,
    DOES_NOT_APPLY,
    EXPLICITLY_NONE,
    JUDGED_BY_CODE,
    JUDGED_BY_MODEL,
    UNCLEAR,
)
from pipeline.schemas.facts import DocumentFacts
from pipeline.schemas.merge import NORMAL, MergeResult

from .contraindications import (
    case_state,
    documented_statements,
    states_by_document,
    verdicts_by_id,
)
from .prompts.tool import CRITERIA, MODEL_CRITERIA

SUITABILITY_FLAGS = ('suitable_for_invasive_procedures', 'suitable_for_bronchoscopy')


def _judgment(met: bool, evidence: str, judged_by: str) -> dict:
    judgment = {'met': met, 'evidence': evidence, 'judged_by': judged_by}
    return judgment


def tissue_sampling(results: list[DocumentFacts]) -> dict:
    recommending = [r for r in results if r.facts.get('tissue_sampling_recommended') is True]
    if not recommending:
        return _judgment(False, 'No document recommends tissue sampling.', JUDGED_BY_CODE)
    quotes = [
        f'doc {r.doc_id}: "{r.facts.get("tissue_sampling_evidence") or "recommended"}"'
        for r in recommending
    ]
    return _judgment(True, '; '.join(quotes), JUDGED_BY_CODE)


def _report_problems(results: list[DocumentFacts]) -> list[str]:
    problems = []
    for result in results:
        for flag in SUITABILITY_FLAGS:
            if result.facts.get(flag) is False:
                problems.append(f'doc {result.doc_id} states {flag} is false')
        abnormal = result.facts.get('abnormal_results')
        if abnormal:
            problems.append(f'doc {result.doc_id} lists abnormal results: {"; ".join(abnormal)}')
    return problems


def _statement_problems(statements: list[dict], verdicts: dict[str, dict]) -> list[str]:
    """A documented contraindication blocks unless the model read it as not concerning the
    requested procedure. One about another procedure (an alternative that was rejected)
    does not block; one whose relevance is unclear does, so a person decides."""
    problems = []
    for statement in statements:
        verdict = verdicts[statement['id']]['verdict']
        if verdict == DOES_NOT_APPLY:
            continue
        text = f'doc {statement["doc"]} documents a contraindication ({statement["procedure"]}): "{statement["quote"]}"'
        if statement['condition']:
            text += f' (condition: {statement["condition"]})'
        if verdict == UNCLEAR:
            text += ' - its relevance to the requested procedure is unclear'
        problems.append(text)
    return problems


def _state_evidence(state: str, statements: list[dict]) -> str:
    """What the three states say once nothing blocks."""
    if state == DOCUMENTED:
        evidence = f'{len(statements)} documented contraindication(s) concern other procedures, not the requested one.'
    elif state == EXPLICITLY_NONE:
        evidence = 'A document explicitly states there is no contraindication; no abnormal result or unsuitability is stated.'
    else:
        evidence = 'No document states a contraindication and none states there is none; no abnormal result is stated.'
    return evidence


def no_contraindication(
    results: list[DocumentFacts], merge: MergeResult, links: list[dict] | None = None
) -> dict:
    """Met when coagulation is normal, no report states the patient unsuitable or lists an
    abnormal result, and every documented contraindication was read as not concerning the
    requested procedure. `links` are the model's verdicts; without them a documented
    contraindication is unresolved. Lung function is not judged here: no rule for it was
    given, and the pulmonary report's own statement is among the flags above."""
    coagulation = merge.value('coagulation_status')
    statements = documented_statements(results)
    verdicts = verdicts_by_id(statements, links)
    problems = []
    if coagulation != NORMAL:
        problems.append(f'coagulation status is {coagulation or "not stated"}')
    problems += _report_problems(results)
    problems += _statement_problems(statements, verdicts)
    if problems:
        return _judgment(False, '; '.join(problems) + '.', JUDGED_BY_CODE)
    state = case_state(states_by_document(results))
    evidence = f'Coagulation {coagulation}; {_state_evidence(state, statements)}'
    return _judgment(True, evidence, JUDGED_BY_CODE)


def code_criteria(
    results: list[DocumentFacts], merge: MergeResult, links: list[dict] | None = None
) -> dict:
    """The criteria decided in code, by name. `links` are the model's verdicts on the
    documented contraindications."""
    decided = {
        'tissue_sampling_recommended': tissue_sampling(results),
        'no_clear_contraindication': no_contraindication(results, merge, links),
    }
    return decided


def all_criteria(decided_by_code: dict, judged_by_model: dict) -> dict:
    """Every criterion in its fixed order, each tagged with who judged it."""
    criteria = {}
    for name in CRITERIA:
        if name in MODEL_CRITERIA:
            criteria[name] = {**judged_by_model[name], 'judged_by': JUDGED_BY_MODEL}
        else:
            criteria[name] = decided_by_code[name]
    return criteria
