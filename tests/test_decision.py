"""Stage 4 with a stand-in client: the schema, the criteria code decides, the case
file, the rule and the shape of the final output."""

from __future__ import annotations

import unittest
from unittest import mock

from pipeline.decision.case_file import build_case_file
from pipeline.decision.contraindications import (
    case_state,
    documented_statements,
    states_by_document,
)
from pipeline.decision.criteria import all_criteria, code_criteria, tissue_sampling
from pipeline.decision.prompts.tool import (
    CRITERIA,
    MODEL_CRITERIA,
    TOOL_NAME,
    load_decision_prompts,
    tool_schema,
)
from pipeline.decision.rule import decide_status, final_reason, review_triggers
from pipeline.decision.stage import decide
from pipeline.llm.bedrock import send as bedrock_send
from pipeline.llm.validate import InvalidToolOutput
from pipeline.merge_check.stage import merge_and_check

from .fixtures import document_facts
from .stand_ins import StubClient


def setUpModule():
    """The stage sends through the configured provider (anthropic); these tests use the
    Bedrock StubClient, so the stage's own `send` is replaced by the Bedrock one for this
    module only. Every call still gets a stand-in client: no real client, no credentials,
    no network."""
    patcher = mock.patch('pipeline.decision.stage.send', new=bedrock_send)
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)


FINDING = 'Suspicious right upper lobe pulmonary nodule'
REASON = 'The documentation supports tissue sampling.'
MODEL_CRITERION = MODEL_CRITERIA[0]


def judgment(met: bool = True, links=None) -> dict:
    """What the model returns: its own criteria, its reading of each documented
    contraindication, the finding and the reason."""
    criteria = {name: {'met': met, 'evidence': 'evidence (doc 1, doc 3)'} for name in MODEL_CRITERIA}
    answer = {
        'criteria': criteria,
        'contraindication_links': links or [],
        'finding': FINDING,
        'reason': REASON,
    }
    return answer


def link(verdict: str, statement_id: str = 'doc2.contraindication1') -> dict:
    answer = {'id': statement_id, 'verdict': verdict, 'reason': 'reason'}
    return answer


# A document states the patient is unsuitable for another approach, with a condition.
OTHER_APPROACH = {
    'contraindications': [
        {
            'quote': 'Not a candidate for transthoracic needle biopsy',
            'procedure': 'transthoracic needle biopsy',
            'condition': 'until the anticoagulant is stopped',
        }
    ]
}


def code_decided(changes=None, links=None) -> dict:
    results = document_facts(changes)
    decided = code_criteria(results, merge_and_check(results), links)
    return decided


def criteria_met(decided: dict) -> dict:
    met = {name: c['met'] for name, c in decided.items()}
    return met


def run_decision(changes=None, model_met=True, links=None):
    results = document_facts(changes)
    merge = merge_and_check(results)
    client = StubClient(lambda arguments: judgment(model_met, links))
    decision = decide(results, merge, client, load_decision_prompts())
    return decision, client


class SchemaTest(unittest.TestCase):
    def test_the_model_judges_two_criteria_each_with_met_and_evidence(self):
        schema = tool_schema()
        criteria = schema['properties']['criteria']
        self.assertEqual(list(criteria['properties']), list(MODEL_CRITERIA))
        self.assertEqual(len(MODEL_CRITERIA), 2)
        for prop in criteria['properties'].values():
            self.assertEqual(prop['required'], ['met', 'evidence'])
        self.assertEqual(
            schema['required'], ['criteria', 'contraindication_links', 'finding', 'reason']
        )

    def test_the_model_answers_each_documented_contraindication_with_a_verdict(self):
        item = tool_schema()['properties']['contraindication_links']['items']
        self.assertEqual(item['required'], ['id', 'verdict', 'reason'])
        self.assertEqual(item['properties']['verdict']['enum'], ['applies', 'does_not_apply', 'unclear'])

    def test_four_criteria_in_all_and_the_model_ones_are_among_them(self):
        self.assertEqual(len(CRITERIA), 4)
        self.assertTrue(set(MODEL_CRITERIA) <= set(CRITERIA))

    def test_prompts_load(self):
        prompts = load_decision_prompts()
        self.assertTrue(prompts.system and prompts.tool_description and prompts.version)

    def test_the_prompt_names_no_particular_procedure_or_lobe(self):
        system = load_decision_prompts().system.lower()
        for word in ('robotic', 'upper lobe', 'transbronchial'):
            self.assertNotIn(word, system)


class CodeCriteriaTest(unittest.TestCase):
    def test_the_supplied_case_meets_the_two_code_criteria(self):
        decided = code_decided()
        self.assertEqual(
            criteria_met(decided),
            {'tissue_sampling_recommended': True, 'no_clear_contraindication': True},
        )
        self.assertEqual({c['judged_by'] for c in decided.values()}, {'code'})

    def test_code_applies_no_lung_rads_or_lung_function_threshold(self):
        low_rads = code_decided({i: {'lung_rads': '2'} for i in (1, 2, 3)})
        low_fev1 = code_decided({5: {'fev1_percent_predicted': 35}})
        self.assertTrue(low_rads['no_clear_contraindication']['met'])
        self.assertTrue(low_fev1['no_clear_contraindication']['met'])
        self.assertEqual(set(low_rads), {'tissue_sampling_recommended', 'no_clear_contraindication'})

    def test_no_recommendation_in_any_document_is_not_met(self):
        changes = {2: {'tissue_sampling_recommended': False}, 3: {'tissue_sampling_recommended': None}}
        met = code_decided(changes)['tissue_sampling_recommended']
        self.assertFalse(met['met'])

    def test_one_document_recommending_is_enough_and_its_quote_is_the_evidence(self):
        changes = {2: {'tissue_sampling_recommended': None}}
        decided = code_decided(changes)['tissue_sampling_recommended']
        self.assertTrue(decided['met'])
        self.assertIn('doc 3', decided['evidence'])
        self.assertIn('tissue sampling recommended', decided['evidence'])

    def test_abnormal_coagulation_is_a_contraindication(self):
        decided = code_decided({4: {'inr': 2.4}})['no_clear_contraindication']
        self.assertFalse(decided['met'])
        self.assertIn('Abnormal', decided['evidence'])

    def test_a_report_saying_unsuitable_or_listing_abnormal_results_blocks(self):
        unsuitable = code_decided({5: {'suitable_for_bronchoscopy': False}})
        self.assertFalse(unsuitable['no_clear_contraindication']['met'])
        abnormal = code_decided({4: {'abnormal_results': ['Creatinine 2.9 mg/dL (high)']}})
        self.assertFalse(abnormal['no_clear_contraindication']['met'])
        self.assertIn('Creatinine', abnormal['no_clear_contraindication']['evidence'])

    def test_missing_coagulation_information_is_not_assumed_safe(self):
        none = {'no_coagulopathy': None, 'platelet_count': None, 'pt_seconds': None, 'inr': None, 'ptt_seconds': None}
        decided = code_decided({4: none, 2: {'coagulation_normal': None}})
        self.assertFalse(decided['no_clear_contraindication']['met'])

    def test_a_contraindication_about_another_approach_does_not_block(self):
        decided = code_decided({2: OTHER_APPROACH}, [link('does_not_apply')])['no_clear_contraindication']
        self.assertTrue(decided['met'])
        self.assertIn('other procedures', decided['evidence'])

    def test_a_contraindication_that_applies_blocks_and_keeps_quote_and_condition(self):
        decided = code_decided({2: OTHER_APPROACH}, [link('applies')])['no_clear_contraindication']
        self.assertFalse(decided['met'])
        self.assertIn('Not a candidate for transthoracic needle biopsy', decided['evidence'])
        self.assertIn('until the anticoagulant is stopped', decided['evidence'])

    def test_an_unclear_or_unanswered_contraindication_blocks_for_a_person_to_decide(self):
        unclear = code_decided({2: OTHER_APPROACH}, [link('unclear')])['no_clear_contraindication']
        unanswered = code_decided({2: OTHER_APPROACH}, [])['no_clear_contraindication']
        self.assertFalse(unclear['met'])
        self.assertIn('unclear', unclear['evidence'])
        self.assertFalse(unanswered['met'])

    def test_an_answer_for_an_unknown_id_resolves_nothing(self):
        decided = code_decided({2: OTHER_APPROACH}, [link('does_not_apply', 'doc9.contraindication1')])
        self.assertFalse(decided['no_clear_contraindication']['met'])

    def test_a_statement_that_names_no_procedure_is_reported_as_not_specified(self):
        changes = {2: {'contraindications': [{'quote': 'Not suitable for the procedure'}]}}
        decided = code_decided(changes, [])['no_clear_contraindication']
        self.assertIn('not specified', decided['evidence'])

    def test_the_evidence_tells_not_addressed_from_explicitly_none(self):
        explicit = code_decided()['no_clear_contraindication']['evidence']
        silent = {
            4: {'suitable_for_invasive_procedures': None, 'no_coagulopathy': None},
            5: {'suitable_for_bronchoscopy': None},
        }
        not_addressed = code_decided(silent)['no_clear_contraindication']
        self.assertIn('explicitly states there is no contraindication', explicit)
        self.assertTrue(not_addressed['met'])
        self.assertIn('none states there is none', not_addressed['evidence'])

    def test_all_criteria_keeps_the_fixed_order_and_tags_who_judged(self):
        decided = code_decided()
        everything = all_criteria(decided, judgment()['criteria'])
        self.assertEqual(list(everything), list(CRITERIA))
        self.assertEqual(everything[MODEL_CRITERION]['judged_by'], 'model')
        self.assertEqual(everything['no_clear_contraindication']['judged_by'], 'code')


class RuleTest(unittest.TestCase):
    GATE = {'critical_contradictions': [], 'minor_contradictions': ['age_years'], 'missing_required': []}

    def all_met(self, **unmet) -> dict:
        criteria = {name: {'met': name not in unmet, 'evidence': 'e'} for name in CRITERIA}
        return criteria

    def test_all_met_and_a_clean_gate_is_approve(self):
        triggers = review_triggers(self.all_met(), self.GATE)
        self.assertEqual((triggers, decide_status(triggers)), ([], 'APPROVE'))

    def test_a_minor_contradiction_does_not_block(self):
        self.assertEqual(review_triggers(self.all_met(), self.GATE), [])

    def test_an_unmet_criterion_is_manual_review(self):
        triggers = review_triggers(self.all_met(no_clear_contraindication=1), self.GATE)
        self.assertEqual(triggers, ['criterion not met: no_clear_contraindication'])
        self.assertEqual(decide_status(triggers), 'MANUAL_REVIEW')

    def test_a_critical_contradiction_is_manual_review(self):
        gate = {**self.GATE, 'critical_contradictions': ['lung_rads']}
        triggers = review_triggers(self.all_met(), gate)
        self.assertEqual(triggers, ['critical contradiction in lung_rads'])

    def test_a_missing_required_field_is_manual_review(self):
        gate = {**self.GATE, 'missing_required': ['cpt_codes']}
        self.assertEqual(decide_status(review_triggers(self.all_met(), gate)), 'MANUAL_REVIEW')

    def test_reason_is_the_models_for_approve_and_lists_triggers_otherwise(self):
        self.assertEqual(final_reason('APPROVE', [], REASON), REASON)
        reason = final_reason('MANUAL_REVIEW', ['missing required field cpt_codes'], REASON)
        self.assertTrue(reason.startswith('Manual review required (missing required field cpt_codes)'))
        self.assertTrue(reason.endswith(REASON))


class StatesTest(unittest.TestCase):
    def states(self, changes=None) -> dict:
        states = states_by_document(document_facts(changes))
        return states

    def test_the_supplied_case_has_explicit_none_where_a_report_says_so_and_silence_elsewhere(self):
        self.assertEqual(
            self.states(),
            {1: 'not_addressed', 2: 'not_addressed', 3: 'not_addressed', 4: 'explicitly_none', 5: 'explicitly_none'},
        )
        self.assertEqual(case_state(self.states()), 'explicitly_none')

    def test_an_explicit_none_statement_in_a_note_counts(self):
        none = {'no_contraindication_statements': [{'quote': 'No contraindication to bronchoscopy'}]}
        self.assertEqual(self.states({2: none})[2], 'explicitly_none')

    def test_a_documented_contraindication_wins_over_an_explicit_none_in_the_same_document(self):
        both = {**OTHER_APPROACH, 'no_contraindication_statements': [{'quote': 'Fit for bronchoscopy'}]}
        states = self.states({2: both})
        self.assertEqual(states[2], 'documented')
        self.assertEqual(case_state(states), 'documented')

    def test_no_document_saying_anything_is_not_addressed(self):
        silent = {
            4: {'suitable_for_invasive_procedures': None, 'no_coagulopathy': None},
            5: {'suitable_for_bronchoscopy': None},
        }
        self.assertEqual(case_state(self.states(silent)), 'not_addressed')

    def test_an_empty_list_is_not_an_explicit_none(self):
        silent = {
            4: {'suitable_for_invasive_procedures': None, 'no_coagulopathy': None},
            5: {'suitable_for_bronchoscopy': None},
            2: {'contraindications': [], 'no_contraindication_statements': []},
        }
        self.assertEqual(case_state(self.states(silent)), 'not_addressed')

    def test_statements_get_ids_and_keep_procedure_and_condition(self):
        statements = documented_statements(document_facts({2: OTHER_APPROACH}))
        self.assertEqual(
            statements,
            [
                {
                    'id': 'doc2.contraindication1',
                    'doc': 2,
                    'quote': 'Not a candidate for transthoracic needle biopsy',
                    'procedure': 'transthoracic needle biopsy',
                    'condition': 'until the anticoagulant is stopped',
                }
            ],
        )


class CaseFileTest(unittest.TestCase):
    def setUp(self):
        results = document_facts()
        merge = merge_and_check(results)
        self.case_file = build_case_file(
            results, merge, {'tissue_sampling_recommended': tissue_sampling(results)}
        )

    def test_facts_carry_their_source_document(self):
        self.assertEqual(self.case_file['facts']['lung_rads'], {'value': '4B', 'doc': 3})

    def test_identifiers_the_decision_does_not_need_are_left_out(self):
        for field in ('mrn', 'case_tracking_number', 'requesting_practice'):
            self.assertNotIn(field, self.case_file['facts'])

    def test_quotes_for_the_criteria_are_included(self):
        evidence = self.case_file['evidence']
        self.assertTrue(evidence['doc2.tissue_sampling_recommended'])
        self.assertIn('doc4.suitability_evidence', evidence)
        self.assertIn('doc5.suitability_evidence', evidence)

    def test_the_gate_lists_what_code_found(self):
        gate = self.case_file['data_gate']
        self.assertEqual(gate['critical_contradictions'], [])
        self.assertEqual(gate['minor_contradictions'], ['age_years'])

    def test_the_model_is_told_what_code_decided_before_asking(self):
        decided = self.case_file['criteria_decided_by_code']
        self.assertEqual(list(decided), ['tissue_sampling_recommended'])
        for name in MODEL_CRITERIA:
            self.assertNotIn(name, decided)

    def test_the_contraindication_review_keeps_the_three_states_apart(self):
        review = self.case_file['contraindication_review']
        self.assertEqual(review['state'], 'explicitly_none')
        self.assertEqual(review['by_document']['1'], 'not_addressed')
        self.assertEqual(review['by_document']['4'], 'explicitly_none')
        self.assertEqual(review['documented'], [])

    def test_documented_statements_reach_the_model_with_their_ids(self):
        results = document_facts({2: OTHER_APPROACH})
        case_file = build_case_file(results, merge_and_check(results), {})
        documented = case_file['contraindication_review']['documented']
        self.assertEqual([s['id'] for s in documented], ['doc2.contraindication1'])
        self.assertEqual(case_file['contraindication_review']['state'], 'documented')


class DecideTest(unittest.TestCase):
    def test_the_supplied_case_is_approved(self):
        decision, client = run_decision()
        self.assertEqual(decision.final['recommendation'], {'status': 'APPROVE', 'reason': REASON})
        self.assertEqual(len(client.calls), 1)
        self.assertEqual(client.calls[0]['toolConfig']['toolChoice'], {'tool': {'name': TOOL_NAME}})

    def test_the_final_criteria_hold_all_four_with_who_judged_them(self):
        criteria = run_decision()[0].final['criteria']
        self.assertEqual(list(criteria), list(CRITERIA))
        self.assertTrue(all(c['met'] for c in criteria.values()))
        self.assertEqual(
            {name for name, c in criteria.items() if c['judged_by'] == 'model'}, set(MODEL_CRITERIA)
        )

    def test_the_required_output_shape(self):
        final = run_decision()[0].final
        self.assertEqual(final['case_id'], 'PA-2025-847291')
        self.assertEqual(final['patient'], {'name': 'Margaret A. Johnson', 'date_of_birth': '1952-03-15', 'mrn': '847291'})
        self.assertEqual(
            final['request'],
            {
                'procedure': 'Robotic-Assisted Transbronchial Lung Biopsy',
                'cpt_codes': ['31629', '31632', '77012'],
                'requested_date': '2025-12-10',
            },
        )
        self.assertEqual(
            final['clinical_summary'],
            {
                'finding': FINDING,
                'nodule_size': '18 x 15 mm',
                'lung_rads': '4B',
                'suv_max': 4.2,
                'fev1_percent': 62,
                'dlco_percent': 58,
                'coagulation_status': 'Normal',
            },
        )

    def test_the_output_reports_the_age_difference_and_the_missing_pet_report(self):
        quality = run_decision()[0].final['data_quality']
        self.assertEqual(quality['critical_contradictions'], [])
        self.assertEqual([c['field'] for c in quality['minor_contradictions']], ['age_years'])
        self.assertIn('PET-CT report', quality['limitations'][0])

    def test_the_call_does_not_carry_the_mrn(self):
        client = run_decision()[1]
        sent = client.calls[0]['messages'][0]['content'][0]['text']
        self.assertNotIn('847291', sent)

    def test_the_model_cannot_overrule_a_criterion_code_decided(self):
        changes = {2: {'tissue_sampling_recommended': False}, 3: {'tissue_sampling_recommended': False}}
        final = run_decision(changes)[0].final
        self.assertEqual(final['recommendation']['status'], 'MANUAL_REVIEW')
        self.assertIn('tissue_sampling_recommended', final['recommendation']['reason'])

    def test_an_unmet_model_criterion_gives_manual_review(self):
        final = run_decision(model_met=False)[0].final
        self.assertEqual(final['recommendation']['status'], 'MANUAL_REVIEW')
        self.assertIn(MODEL_CRITERION, final['recommendation']['reason'])

    def test_a_critical_contradiction_gives_manual_review_even_if_the_model_agrees(self):
        final = run_decision({1: {'lung_rads': '3'}})[0].final
        self.assertEqual(final['recommendation']['status'], 'MANUAL_REVIEW')
        self.assertEqual(final['data_quality']['critical_contradictions'], ['lung_rads'])

    def test_missing_information_gives_manual_review(self):
        final = run_decision({1: {'cpt_codes': None}})[0].final
        self.assertEqual(final['recommendation']['status'], 'MANUAL_REVIEW')
        self.assertEqual(final['request']['cpt_codes'], [])
        self.assertEqual(final['data_quality']['missing_required'], ['cpt_codes'])

    def test_an_empty_cpt_list_is_missing_information_too(self):
        final = run_decision({1: {'cpt_codes': []}})[0].final
        self.assertEqual(final['recommendation']['status'], 'MANUAL_REVIEW')
        self.assertEqual(final['data_quality']['missing_required'], ['cpt_codes'])

    def test_a_contraindication_about_another_approach_still_approves_and_is_reported(self):
        final = run_decision({2: OTHER_APPROACH}, links=[link('does_not_apply')])[0].final
        self.assertEqual(final['recommendation']['status'], 'APPROVE')
        report = final['additional_details']['contraindications']
        self.assertEqual(report['state'], 'documented')
        self.assertEqual(report['documented'][0]['applies_to_requested_procedure'], 'does_not_apply')
        self.assertEqual(report['documented'][0]['condition'], 'until the anticoagulant is stopped')

    def test_a_contraindication_that_applies_gives_manual_review(self):
        final = run_decision({2: OTHER_APPROACH}, links=[link('applies')])[0].final
        self.assertEqual(final['recommendation']['status'], 'MANUAL_REVIEW')
        self.assertIn('no_clear_contraindication', final['recommendation']['reason'])
        self.assertFalse(final['criteria']['no_clear_contraindication']['met'])

    def test_the_final_output_reports_the_three_states_for_the_supplied_case(self):
        report = run_decision()[0].final['additional_details']['contraindications']
        self.assertEqual(report['state'], 'explicitly_none')
        self.assertEqual(report['documented'], [])

    def test_a_malformed_model_answer_is_refused(self):
        results = document_facts()
        merge = merge_and_check(results)
        bad = StubClient(
            lambda arguments: {
                'criteria': {},
                'contraindication_links': [],
                'finding': FINDING,
                'reason': REASON,
            }
        )
        with self.assertRaises(InvalidToolOutput):
            decide(results, merge, bad, load_decision_prompts())


if __name__ == '__main__':
    unittest.main()
