"""Stage 2 with a stand-in client: the schemas, the prompts and one call per document."""

from __future__ import annotations

import unittest

from unittest import mock

from pipeline.config.llm import FACT_TOOLS_STRICT
from pipeline.fact_extraction.prompts.fields import FIELDS, TITLES
from pipeline.fact_extraction.prompts.tool import TOOL_NAMES, load_fact_prompts, tool_name, tool_schema
from pipeline.fact_extraction.stage import extract_facts
from pipeline.llm.bedrock import send as bedrock_send
from pipeline.llm.validate import InvalidToolOutput
from pipeline.schemas.documents import Document, ExtractedText, Page

from .fixtures import facts_of
from .stand_ins import StubClient

# Identifiers the decision does not need: no schema may ask for them.
SENSITIVE = ('mbi', 'medicare', 'address', 'phone', 'fax', 'email', 'npi', 'tax_id', 'race', 'ethnicity', 'zip')


def setUpModule():
    """The stage sends through the configured provider (anthropic); these tests use the
    Bedrock StubClient, so the stage's own `send` is replaced by the Bedrock one for this
    module only. Every call still gets a stand-in client: no real client, no credentials,
    no network."""
    patcher = mock.patch('pipeline.fact_extraction.stage.send', new=bedrock_send)
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)


def five_documents() -> ExtractedText:
    documents = [Document(i, f'0{i}_x.pdf', 1) for i in range(1, 6)]
    pages = [Page(i, f'0{i}_x.pdf', 1, f'TEXT-OF-DOCUMENT-{i}') for i in range(1, 6)]
    text = ExtractedText(documents, pages)
    return text


def facts_for(arguments: dict) -> dict:
    """Valid facts for the document whose schema the call carries."""
    schema = arguments['toolConfig']['tools'][0]['toolSpec']['inputSchema']['json']
    doc_id = next(i for i in FIELDS if tool_schema(i) == schema)
    return facts_of(doc_id)


class SchemaTest(unittest.TestCase):
    def test_the_lab_schema_asks_for_reference_ranges_and_abnormal_results(self):
        for field in ('pt_reference_range', 'inr_reference_range', 'ptt_reference_range',
                      'platelet_reference_range', 'abnormal_results'):
            self.assertIn(field, FIELDS[4])

    def test_every_document_asks_for_documented_and_explicitly_none_contraindications(self):
        for doc_id in FIELDS:
            for field in ('contraindications', 'no_contraindication_statements'):
                self.assertIn(field, FIELDS[doc_id], (doc_id, field))

    def test_a_contraindication_keeps_its_quote_procedure_and_condition(self):
        item = FIELDS[2]['contraindications']['items']
        self.assertEqual(set(item['properties']), {'quote', 'procedure', 'condition'})
        self.assertEqual(item['required'], ['quote'])

    def test_every_document_has_a_title_and_fields(self):
        self.assertEqual(set(FIELDS), set(TITLES))
        self.assertEqual(set(FIELDS), {1, 2, 3, 4, 5})

    def test_every_property_is_a_plain_type_and_none_is_required(self):
        for doc_id in FIELDS:
            schema = tool_schema(doc_id)
            self.assertNotIn('required', schema)
            self.assertFalse(schema['additionalProperties'])
            for name, prop in schema['properties'].items():
                self.assertIsInstance(prop['type'], str, (doc_id, name))
                self.assertNotIn('anyOf', prop, (doc_id, name))

    def test_each_document_has_its_own_tool_name(self):
        names = [tool_name(doc_id) for doc_id in FIELDS]
        self.assertEqual(len(set(names)), len(FIELDS))
        self.assertEqual(set(TOOL_NAMES), set(FIELDS))

    def test_the_fact_tools_are_not_sent_as_strict_tools(self):
        self.assertFalse(FACT_TOOLS_STRICT)

    def test_no_sensitive_field_is_asked_for(self):
        for doc_id, fields in FIELDS.items():
            for name in fields:
                for word in SENSITIVE:
                    self.assertNotIn(word, name.lower(), (doc_id, name))

    def test_each_document_asks_for_what_the_decision_needs(self):
        self.assertIn('cpt_codes', FIELDS[1])
        self.assertIn('requested_date_of_service', FIELDS[1])
        self.assertIn('tissue_sampling_recommended', FIELDS[2])
        self.assertIn('tissue_sampling_recommended', FIELDS[3])
        self.assertIn('suitable_for_invasive_procedures', FIELDS[4])
        self.assertIn('suitable_for_bronchoscopy', FIELDS[5])
        self.assertIn('dlco_percent_predicted', FIELDS[5])

    def test_the_same_field_has_the_same_name_in_every_document(self):
        for name in ('patient_name', 'date_of_birth', 'mrn', 'nodule_max_mm', 'lung_rads', 'fev1_percent_predicted'):
            holders = [d for d, fields in FIELDS.items() if name in fields]
            self.assertGreaterEqual(len(holders), 2, name)

    def test_height_is_asked_for_as_printed_text_next_to_the_numeric_fields(self):
        for doc_id in (2, 5):
            fields = FIELDS[doc_id]
            self.assertEqual(fields['height_text']['type'], 'string', doc_id)
            self.assertIn('height_value', fields)
            self.assertIn('height_unit', fields)
            self.assertLess(list(fields).index('height_text'), list(fields).index('height_value'))

    def test_the_descriptions_keep_risk_comparisons_and_preferences_out_of_contraindications(self):
        description = FIELDS[2]['contraindications']['description']
        self.assertIn('comparison of the risks', description)
        self.assertIn('preference', description)
        self.assertIn('procedure_rationale', description)
        self.assertIn('cannot be reached', description)

    def test_the_fixtures_are_valid_for_the_schemas(self):
        for doc_id in FIELDS:
            self.assertEqual(list(facts_of(doc_id)), list(FIELDS[doc_id]))


class PromptsTest(unittest.TestCase):
    def test_prompts_load_with_their_placeholders(self):
        prompts = load_fact_prompts()
        self.assertIn('{title}', prompts.tool_description)
        for placeholder in ('{title}', '{file_name}', '{pages}'):
            self.assertIn(placeholder, prompts.user_message)
        self.assertTrue(prompts.system)
        self.assertTrue(prompts.version)

    def test_the_prompt_tells_the_model_to_leave_out_what_is_not_stated_and_not_to_guess(self):
        system = load_fact_prompts().system
        self.assertIn('leave it out', system)
        self.assertIn('never send null', system)
        self.assertIn('Never guess', system)

    def test_the_prompt_keeps_not_addressed_apart_from_no_contraindication(self):
        system = load_fact_prompts().system
        self.assertIn('contraindications', system)
        self.assertIn('no_contraindication_statements', system)
        self.assertIn('Do not send an empty list', system)

    def test_the_prompt_copies_the_height_as_printed_and_never_converts_it(self):
        system = load_fact_prompts().system
        self.assertIn('height_text', system)
        self.assertIn('combined feet-and-inches', system)
        self.assertIn('leave out `height_value` and `height_unit`', system)
        self.assertIn('is not 5.4 ft', system)
        self.assertIn('Never convert a unit', system)
        self.assertIn('copy the metric one', system)

    def test_the_prompt_separates_risk_comparisons_and_preferences_from_contraindications(self):
        system = load_fact_prompts().system
        self.assertIn('comparison of procedural risks', system)
        self.assertIn('is not, by itself, a contraindication', system)
        self.assertIn('Preferring one procedure over another', system)
        self.assertIn('unsuitability, avoidance or postponement', system)
        self.assertIn('`procedure_rationale` or `alternatives_considered`', system)
        self.assertIn('cannot be reached through a particular approach', system)

    def test_the_prompt_is_generic_and_the_version_was_bumped(self):
        prompts = load_fact_prompts()
        self.assertEqual(prompts.version, 'fact-extraction-5')
        self.assertNotIn('pneumothorax', prompts.system.lower())


class ExtractFactsTest(unittest.TestCase):
    def setUp(self):
        self.text = five_documents()
        self.client = StubClient(facts_for)
        self.results = extract_facts(self.text, self.client, load_fact_prompts())

    def test_one_call_per_document_in_order(self):
        self.assertEqual(len(self.client.calls), 5)
        self.assertEqual([r.doc_id for r in self.results], [1, 2, 3, 4, 5])
        self.assertEqual([r.title for r in self.results], [TITLES[i] for i in range(1, 6)])

    def test_each_call_carries_only_its_own_document(self):
        for call, doc_id in zip(self.client.calls, range(1, 6)):
            sent = call['messages'][0]['content'][0]['text']
            self.assertIn(f'TEXT-OF-DOCUMENT-{doc_id}', sent)
            self.assertIn(TITLES[doc_id], sent)
            for other in set(range(1, 6)) - {doc_id}:
                self.assertNotIn(f'TEXT-OF-DOCUMENT-{other}', sent)

    def test_each_call_uses_its_documents_schema_and_the_one_tool(self):
        for call, doc_id in zip(self.client.calls, range(1, 6)):
            spec = call['toolConfig']['tools'][0]['toolSpec']
            self.assertEqual(spec['name'], tool_name(doc_id))
            self.assertEqual(spec['inputSchema']['json'], tool_schema(doc_id))
            self.assertIn(TITLES[doc_id], spec['description'])
            self.assertEqual(call['toolConfig']['toolChoice'], {'tool': {'name': tool_name(doc_id)}})

    def test_each_call_names_its_file_in_the_message(self):
        for call, doc_id in zip(self.client.calls, range(1, 6)):
            sent = call['messages'][0]['content'][0]['text']
            self.assertIn(f'0{doc_id}_x.pdf', sent)

    def test_the_facts_are_what_the_tool_returned_with_usage(self):
        for result in self.results:
            self.assertEqual(result.facts, facts_of(result.doc_id))
            self.assertEqual((result.input_tokens, result.output_tokens), (1000, 200))


class RequestAndDataFlowTest(unittest.TestCase):
    """Stand-in client: these check what is sent and how a reply is carried through the
    stage. They say nothing about how the live model classifies a statement."""

    def test_the_request_carries_the_height_and_contraindication_instructions(self):
        client = StubClient(facts_for)
        extract_facts(five_documents(), client, load_fact_prompts())
        for call in client.calls:
            system = call['system'][0]['text']
            self.assertIn('height_text', system)
            self.assertIn('is not, by itself, a contraindication', system)

    def test_a_combined_height_and_a_rationale_are_carried_through_as_returned(self):
        rationale = ['reason given for the chosen approach']

        def respond(arguments):
            facts = facts_for(arguments)
            if 'height_text' in facts:
                facts = {**facts, 'height_text': '5\'4"', 'height_value': None, 'height_unit': None}
            if 'procedure_rationale' in facts:
                facts = {**facts, 'procedure_rationale': rationale, 'contraindications': None}
            return facts

        results = extract_facts(five_documents(), StubClient(respond), load_fact_prompts())
        note, request_form = results[1].facts, results[0].facts
        self.assertEqual(note['height_text'], '5\'4"')
        self.assertIsNone(note['height_value'])
        self.assertEqual(request_form['procedure_rationale'], rationale)
        self.assertIsNone(request_form['contraindications'])


class ValidationTest(unittest.TestCase):
    def extract_with(self, change: dict):
        def respond(arguments):
            facts = facts_for(arguments)
            return {**facts, **change} if 'fev1_percent_predicted' in facts else facts

        return extract_facts(five_documents(), StubClient(respond), load_fact_prompts())

    def test_a_percentage_written_as_text_is_refused_naming_the_field(self):
        with self.assertRaises(InvalidToolOutput) as caught:
            self.extract_with({'fev1_percent_predicted': '62%'})
        self.assertIn('fev1_percent_predicted', str(caught.exception))

    def test_a_field_left_out_comes_back_as_none_in_schema_order(self):
        client = StubClient(lambda arguments: {})
        results = extract_facts(five_documents(), client, load_fact_prompts())
        for result in results:
            self.assertEqual(list(result.facts), list(FIELDS[result.doc_id]))
            self.assertTrue(all(value is None for value in result.facts.values()))

    def test_a_null_sent_anyway_is_treated_as_left_out(self):
        client = StubClient(lambda arguments: {'patient_name': None})
        results = extract_facts(five_documents(), client, load_fact_prompts())
        self.assertIsNone(results[0].facts['patient_name'])

    def test_a_field_outside_the_documents_schema_is_refused(self):
        client = StubClient(lambda arguments: {'not_a_field': 1})
        with self.assertRaises(InvalidToolOutput):
            extract_facts(five_documents(), client, load_fact_prompts())

    def test_an_unknown_lobe_is_refused(self):
        with self.assertRaises(InvalidToolOutput):
            self.extract_with({'nodule_lobe': 'upper right'})

    def test_the_extraction_prompt_has_no_patient_in_it(self):
        system = load_fact_prompts().system.lower()
        self.assertNotIn('johnson', system)
        self.assertNotIn('margaret', system)


if __name__ == '__main__':
    unittest.main()
