"""Stage 3: merge, comparison and required fields (code only)."""

from __future__ import annotations

import unittest

from pipeline.config.merge_check import BODY_MEASURES, CRITICAL_FIELDS, MINOR_FIELDS, SOURCE_PRIORITY
from pipeline.merge_check.compare import age_on, same_value
from pipeline.merge_check.limitations import derive_limitations
from pipeline.merge_check.merge import facts_by_doc
from pipeline.merge_check.normalize import normalize_lung_rads, normalize_name
from pipeline.merge_check.ranges import parse_range, within_range
from pipeline.merge_check.stage import merge_and_check
from pipeline.merge_check.units import convert_measure, feet_inches_to_cm, with_metric_body

from .fixtures import document_facts

# The lab report states no coagulation number and no statement.
NO_COAGULATION_DATA = {
    'no_coagulopathy': None,
    'platelet_count': None,
    'pt_seconds': None,
    'inr': None,
    'ptt_seconds': None,
}


def comparison(result, field):
    found = [c for c in result.comparisons if c.field == field]
    return found[0] if found else None


class SameValueTest(unittest.TestCase):
    def test_numbers_within_tolerance(self):
        self.assertTrue(same_value(162.6, 163, 1.0))
        self.assertFalse(same_value(18, 19, 0.5))
        self.assertFalse(same_value(72, 73, 0))

    def test_text_ignores_case_spaces_and_punctuation(self):
        self.assertTrue(same_value('Margaret A. Johnson', 'margaret a johnson', None))
        self.assertFalse(same_value('RUL', 'RLL', None))


class AgeTest(unittest.TestCase):
    def test_age_on_a_date(self):
        self.assertEqual(age_on('1952-03-15', '2025-12-10'), 73)
        self.assertEqual(age_on('1952-03-15', '2025-03-14'), 72)


class SuppliedCaseTest(unittest.TestCase):
    def setUp(self):
        self.result = merge_and_check(document_facts())

    def test_the_age_difference_is_minor_and_explained(self):
        age = comparison(self.result, 'age_years')
        self.assertFalse(age.consistent)
        self.assertEqual(age.severity, 'minor')
        self.assertEqual(age.values, {1: 72, 2: 72, 3: 72, 5: 73})
        self.assertIn('73', age.note)

    def test_the_age_difference_alone_does_not_trigger_review(self):
        self.assertEqual(self.result.critical_contradictions, [])
        self.assertEqual([c.field for c in self.result.minor_contradictions], ['age_years'])
        self.assertEqual(self.result.missing_required, [])

    def test_name_written_differently_is_not_a_contradiction(self):
        results = document_facts({4: {'patient_name': 'MARGARET A JOHNSON'}})
        self.assertTrue(comparison(merge_and_check(results), 'patient_name').consistent)

    def test_height_rounding_is_not_a_contradiction(self):
        self.assertTrue(comparison(self.result, 'height_cm').consistent)

    def test_each_field_comes_from_its_preferred_document(self):
        merged = self.result.merged
        self.assertEqual(merged['nodule_dimensions_text'].value, '18 x 15 mm')
        self.assertEqual(merged['nodule_max_mm'].source_doc, 3)
        self.assertEqual(merged['nodule_max_mm'].also_in, [1, 2])
        self.assertEqual(merged['fev1_percent_predicted'].source_doc, 5)
        self.assertEqual(merged['mrn'].source_doc, 2)
        self.assertEqual(merged['cpt_codes'].source_doc, 1)
        self.assertEqual(merged['pet_suv_max'].source_doc, 2)

    def test_coagulation_status_comes_from_the_lab_report(self):
        status = self.result.merged['coagulation_status']
        self.assertEqual((status.value, status.source_doc), ('Normal', 4))

    def test_coagulation_falls_back_to_the_clinical_note(self):
        results = document_facts({4: NO_COAGULATION_DATA})
        status = merge_and_check(results).merged['coagulation_status']
        self.assertEqual((status.value, status.source_doc), ('Normal', 2))

    def test_coagulation_numbers_in_range_count_without_a_written_statement(self):
        results = document_facts({4: {'no_coagulopathy': None}})
        status = merge_and_check(results).merged['coagulation_status']
        self.assertEqual((status.value, status.source_doc), ('Normal', 4))

    def test_an_abnormal_lab_is_reported_abnormal(self):
        results = document_facts({4: {'no_coagulopathy': False}})
        self.assertEqual(merge_and_check(results).value('coagulation_status'), 'Abnormal')

    def test_an_out_of_range_inr_beats_a_reassuring_statement(self):
        results = document_facts({4: {'inr': 2.4}})
        status = merge_and_check(results).merged['coagulation_status']
        self.assertEqual((status.value, status.source_doc), ('Abnormal', 4))

    def test_a_low_platelet_count_is_abnormal(self):
        results = document_facts({4: {'platelet_count': 80}})
        self.assertEqual(merge_and_check(results).value('coagulation_status'), 'Abnormal')

    def test_the_merge_does_not_depend_on_the_order_of_the_results(self):
        results = document_facts()
        reversed_result = merge_and_check(list(reversed(results)))
        self.assertEqual(reversed_result.merged, merge_and_check(results).merged)


class CriticalContradictionTest(unittest.TestCase):
    def test_a_different_lung_rads_is_critical(self):
        result = merge_and_check(document_facts({1: {'lung_rads': '3'}}))
        self.assertEqual([c.field for c in result.critical_contradictions], ['lung_rads'])

    def test_a_different_mrn_is_critical(self):
        result = merge_and_check(document_facts({5: {'mrn': '111111'}}))
        self.assertIn('mrn', [c.field for c in result.critical_contradictions])

    def test_a_different_nodule_lobe_is_critical(self):
        result = merge_and_check(document_facts({2: {'nodule_lobe': 'LLL'}}))
        self.assertIn('nodule_lobe', [c.field for c in result.critical_contradictions])

    def test_a_field_stated_by_one_document_is_not_compared(self):
        both = merge_and_check(document_facts())
        self.assertEqual(sorted(comparison(both, 'dlco_percent_predicted').values), [2, 5])
        one = merge_and_check(document_facts({2: {'dlco_percent_predicted': None}}))
        self.assertIsNone(comparison(one, 'dlco_percent_predicted'))


class MissingRequiredTest(unittest.TestCase):
    def test_missing_cpt_codes_and_date_are_listed(self):
        result = merge_and_check(document_facts({1: {'cpt_codes': None, 'requested_date_of_service': None}}))
        self.assertEqual(result.missing_required, ['cpt_codes', 'requested_date_of_service'])

    def test_no_coagulation_information_is_missing(self):
        result = merge_and_check(
            document_facts({4: NO_COAGULATION_DATA, 2: {'coagulation_normal': None}})
        )
        self.assertEqual(result.missing_required, ['coagulation_status'])

    def test_an_empty_list_or_text_is_not_a_stated_value(self):
        result = merge_and_check(document_facts({1: {'cpt_codes': [], 'procedure_name': ''}}))
        self.assertEqual(result.missing_required, ['procedure_name', 'cpt_codes'])
        self.assertNotIn('cpt_codes', result.merged)


class NormalizeTest(unittest.TestCase):
    def test_names_in_different_layouts_are_the_same_person(self):
        names = ['JOHNSON, MARGARET A.', 'Margaret A. Johnson', 'margaret johnson', 'Margaret Johnson, MD']
        self.assertEqual({normalize_name(name) for name in names}, {'margaret johnson'})
        self.assertNotEqual(normalize_name('Margaret Johnson'), normalize_name('Margaret Jones'))

    def test_lung_rads_written_two_ways_is_one_category(self):
        for written in ('4B', '4b', 'Category 4B', 'Lung-RADS 4B (>15mm solid)'):
            self.assertEqual(normalize_lung_rads(written), '4B', written)
        self.assertEqual(normalize_lung_rads('3'), '3')
        self.assertNotEqual(normalize_lung_rads('4A'), normalize_lung_rads('4B'))

    def test_a_different_spelling_is_not_a_critical_contradiction(self):
        results = document_facts({1: {'lung_rads': 'Category 4B', 'patient_name': 'Margaret Johnson'}})
        self.assertEqual(merge_and_check(results).critical_contradictions, [])

    def test_a_different_person_is_critical(self):
        result = merge_and_check(document_facts({4: {'patient_name': 'Susan Williams'}}))
        self.assertIn('patient_name', [c.field for c in result.critical_contradictions])


class RangesTest(unittest.TestCase):
    def test_ranges_as_labs_print_them(self):
        self.assertEqual(parse_range('11.0-13.5'), (11.0, 13.5))
        self.assertEqual(parse_range('4.0 – 11.0 x10³/µL'), (4.0, 11.0))
        self.assertEqual(parse_range('<1.2'), (None, 1.2))
        self.assertEqual(parse_range('>60'), (60.0, None))
        self.assertIsNone(parse_range('see comment'))
        self.assertIsNone(parse_range(None))

    def test_a_value_against_a_range(self):
        self.assertTrue(within_range(12.1, (11.0, 13.5)))
        self.assertFalse(within_range(14, (11.0, 13.5)))
        self.assertTrue(within_range(72, (60.0, None)))
        self.assertFalse(within_range(1.5, (None, 1.2)))


class CompareEveryFieldTest(unittest.TestCase):
    def test_a_brock_difference_is_now_critical(self):
        result = merge_and_check(document_facts({2: {'brock_risk_pct': 40}}))
        self.assertIn('brock_risk_pct', [c.field for c in result.critical_contradictions])

    def test_a_difference_comes_with_a_verbal_note_naming_the_documents(self):
        result = merge_and_check(
            document_facts({1: {'pet_date': '2025-10-28'}, 2: {'pet_date': '2025-10-29'}})
        )
        found = comparison(result, 'pet_date')
        self.assertFalse(found.consistent)
        self.assertIn('doc 1', found.note)
        self.assertIn('doc 2', found.note)

    def test_a_shared_field_nobody_listed_is_still_compared(self):
        unlisted = merge_and_check(
            document_facts(
                {2: {'requesting_provider_name': 'Susan Williams'}, 1: {'requesting_provider_name': 'David Chen, MD'}}
            )
        )
        self.assertEqual(comparison(unlisted, 'requesting_provider_name').severity, 'minor')
        self.assertFalse(comparison(unlisted, 'requesting_provider_name').consistent)

    def test_free_text_fields_are_not_compared(self):
        result = merge_and_check(
            document_facts(
                {
                    1: {'nodule_location_text': 'RUL, segment 2, peripheral'},
                    2: {'nodule_location_text': 'Right upper lobe'},
                }
            )
        )
        self.assertIsNone(comparison(result, 'nodule_location_text'))


class LimitationsTest(unittest.TestCase):
    def test_the_missing_pet_report_is_noted_when_pet_results_are_stated(self):
        limitations = derive_limitations(merge_and_check(document_facts()))
        self.assertEqual(len(limitations), 1)
        self.assertIn('PET-CT report', limitations[0])
        self.assertIn('01', limitations[0])
        self.assertIn('02', limitations[0])

    def test_nothing_is_said_about_a_pet_report_when_no_pet_result_is_stated(self):
        no_pet = {'pet_suv_max': None, 'pet_date': None, 'pet_fdg_uptake': None}
        results = document_facts({1: no_pet, 2: {**no_pet, 'pet_suspicious_for_malignancy': None}})
        self.assertEqual(derive_limitations(merge_and_check(results)), [])


class UnitsTest(unittest.TestCase):
    def test_inches_and_pounds_are_converted(self):
        self.assertEqual(convert_measure(64, 'in', BODY_MEASURES[0][3], 1), 162.6)
        self.assertEqual(convert_measure(156, 'lb', BODY_MEASURES[1][3], 1), 70.8)

    def test_a_missing_value_or_unit_gives_none(self):
        self.assertIsNone(convert_measure(None, 'in', BODY_MEASURES[0][3], 1))
        self.assertIsNone(convert_measure(64, None, BODY_MEASURES[0][3], 1))

    def test_the_converted_copy_replaces_the_printed_fields(self):
        facts = {'height_value': 64, 'height_unit': 'in', 'weight_value': 156, 'weight_unit': 'lb'}
        derived = with_metric_body(facts)
        self.assertEqual(derived, {'height_cm': 162.6, 'weight_kg': 70.8})
        self.assertIn('height_unit', facts)

    def test_a_height_in_inches_matches_one_in_cm(self):
        results = document_facts({5: {'height_value': 64, 'height_unit': 'in'}})
        self.assertTrue(comparison(merge_and_check(results), 'height_cm').consistent)


COMBINED = '5\'4"'
NO_NUMERIC_HEIGHT = {'height_value': None, 'height_unit': None}


class CombinedHeightTest(unittest.TestCase):
    def test_five_feet_four_inches_is_162_6_cm(self):
        self.assertEqual(feet_inches_to_cm(COMBINED), 162.6)
        derived = with_metric_body({'height_text': COMBINED, **NO_NUMERIC_HEIGHT})
        self.assertEqual(derived['height_cm'], 162.6)

    def test_equivalent_symbols_and_optional_whitespace_give_the_same_height(self):
        written = [
            '5\'4"',
            '5\' 4"',
            ' 5 \' 4 " ',
            '5\u20324\u2033',
            '5\u20194\u201d',
            '5\'4\'\'',
            '5\u20194\u2019\u2019',
        ]
        for text in written:
            self.assertEqual(feet_inches_to_cm(text), 162.6, text)

    def test_other_heights_use_feet_times_12_plus_inches_times_2_54(self):
        self.assertEqual(feet_inches_to_cm('6\'0"'), 182.9)
        self.assertEqual(feet_inches_to_cm('5\'11"'), 180.3)
        self.assertEqual(feet_inches_to_cm('5\'0"'), 152.4)

    def test_invalid_notation_is_not_a_combined_height(self):
        invalid = [
            '5\'12"',
            '5\'13"',
            '5\'-1"',
            '5.4 ft',
            '5.4',
            '163 cm',
            '5\'',
            '5\'4',
            'five foot four',
            'about 5\'4"',
            '',
            None,
            64,
        ]
        for text in invalid:
            self.assertIsNone(feet_inches_to_cm(text), text)

    def test_unrecognized_notation_invents_no_height_and_does_not_crash(self):
        derived = with_metric_body({'height_text': '5\'12"', **NO_NUMERIC_HEIGHT})
        self.assertIsNone(derived['height_cm'])
        self.assertNotIn('height_text', derived)

    def test_a_missing_numeric_height_does_not_overwrite_the_parsed_one(self):
        derived = with_metric_body(
            {'height_text': COMBINED, 'height_value': None, 'height_unit': None}
        )
        self.assertEqual(derived['height_cm'], 162.6)

    def test_single_unit_conversions_still_work_with_height_text_present(self):
        cm = with_metric_body({'height_text': '163 cm', 'height_value': 163, 'height_unit': 'cm'})
        inches = with_metric_body({'height_text': '64 in', 'height_value': 64, 'height_unit': 'in'})
        feet = with_metric_body({'height_value': 5, 'height_unit': 'ft'})
        self.assertEqual(cm['height_cm'], 163)
        self.assertEqual(inches['height_cm'], 162.6)
        self.assertEqual(feet['height_cm'], 152.4)

    def test_height_text_is_removed_from_the_derived_copy_only(self):
        facts = {'height_text': COMBINED, **NO_NUMERIC_HEIGHT, 'weight_value': 156, 'weight_unit': 'lb'}
        before = dict(facts)
        derived = with_metric_body(facts)
        self.assertNotIn('height_text', derived)
        self.assertEqual(derived['weight_kg'], 70.8)
        self.assertEqual(facts, before)

    def test_the_original_facts_are_left_unchanged(self):
        results = document_facts({2: {'height_text': COMBINED, **NO_NUMERIC_HEIGHT}})
        before = [dict(result.facts) for result in results]
        merge_and_check(results)
        self.assertEqual([result.facts for result in results], before)
        self.assertEqual(results[1].facts['height_text'], COMBINED)

    def test_combined_in_one_document_and_cm_in_another_is_not_a_contradiction(self):
        # Starts from the notation as extracted; nothing is converted by hand.
        results = document_facts(
            {
                2: {'height_text': COMBINED, **NO_NUMERIC_HEIGHT},
                5: {'height_text': '163 cm', 'height_value': 163, 'height_unit': 'cm'},
            }
        )
        result = merge_and_check(results)
        height = comparison(result, 'height_cm')
        self.assertEqual(height.values, {2: 162.6, 5: 163})
        self.assertTrue(height.consistent)
        self.assertNotIn('height_cm', [c.field for c in result.minor_contradictions])
        self.assertIsNone(comparison(result, 'height_text'))


class ConfigTest(unittest.TestCase):
    def test_compared_fields_are_known_fields(self):
        stated = {field for facts in facts_by_doc(document_facts()).values() for field in facts}
        for field in {*CRITICAL_FIELDS, *MINOR_FIELDS}:
            self.assertIn(field, stated)

    def test_priority_lists_only_documents_that_have_the_field(self):
        by_doc = facts_by_doc(document_facts())
        for field, order in SOURCE_PRIORITY.items():
            for doc_id in order:
                self.assertIn(field, by_doc[doc_id], (field, doc_id))


if __name__ == '__main__':
    unittest.main()
