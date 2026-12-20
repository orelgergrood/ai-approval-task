"""The shared LLM layer with stand-in clients: request shape, tool reading, error
translation and the missing-credentials refusal."""

from __future__ import annotations

import unittest
from unittest import mock

import botocore.exceptions

from pipeline.fact_extraction.prompts.tool import PROMPTS_DIR
from pipeline.llm.bedrock import CallError, NoAWSCredentials, make_client, send
from pipeline.llm.converse import LLMRequest, converse_arguments, tool_input
from pipeline.llm.prompts import fill_template, load_prompt

from .stand_ins import FailingClient, StubClient, converse_reply

REQUEST = LLMRequest(
    model_id='us.anthropic.claude-sonnet-4-6',
    system_prompt='instructions',
    user_text='the document',
    tool_name='record_x',
    tool_description='records x',
    input_schema={'type': 'object'},
    max_tokens=100,
    temperature=0.0,
)


class ConverseArgumentsTest(unittest.TestCase):
    def setUp(self):
        self.arguments = converse_arguments(REQUEST)

    def test_the_tool_is_the_only_one_and_is_forced(self):
        config = self.arguments['toolConfig']
        self.assertEqual(len(config['tools']), 1)
        self.assertEqual(config['tools'][0]['toolSpec']['name'], 'record_x')
        self.assertEqual(config['toolChoice'], {'tool': {'name': 'record_x'}})

    def test_the_schema_is_sent_as_json(self):
        spec = self.arguments['toolConfig']['tools'][0]['toolSpec']
        self.assertEqual(spec['inputSchema'], {'json': {'type': 'object'}})

    def test_prompt_and_text_are_sent(self):
        self.assertEqual(self.arguments['system'], [{'text': 'instructions'}])
        self.assertEqual(self.arguments['messages'][0]['content'], [{'text': 'the document'}])

    def test_thinking_off_and_temperature_zero(self):
        self.assertEqual(self.arguments['additionalModelRequestFields'], {'thinking': {'type': 'disabled'}})
        self.assertEqual(self.arguments['inferenceConfig'], {'maxTokens': 100, 'temperature': 0.0})


class ToolInputTest(unittest.TestCase):
    def test_reads_the_tool_input(self):
        reply = converse_reply('record_x', {'a': 1})
        self.assertEqual(tool_input(reply, 'record_x'), {'a': 1})

    def test_a_text_reply_is_an_error(self):
        with self.assertRaises(ValueError):
            tool_input(converse_reply(None), 'record_x')

    def test_another_tool_is_an_error(self):
        with self.assertRaises(ValueError):
            tool_input(converse_reply('other', {}), 'record_x')


class SendTest(unittest.TestCase):
    def test_returns_tool_input_and_usage(self):
        client = StubClient(lambda arguments: {'a': 1})
        reply = send(client, REQUEST)
        self.assertEqual(reply.tool_input, {'a': 1})
        self.assertEqual((reply.input_tokens, reply.output_tokens), (1000, 200))
        self.assertEqual(len(client.calls), 1)

    def test_a_client_error_names_the_model_and_the_tool(self):
        error = botocore.exceptions.ClientError(
            {'Error': {'Code': 'ThrottlingException', 'Message': 'slow down'}}, 'Converse'
        )
        with self.assertRaises(CallError) as caught:
            send(FailingClient(error), REQUEST)
        message = str(caught.exception)
        for part in ('ThrottlingException', 'slow down', REQUEST.model_id, 'record_x'):
            self.assertIn(part, message)


class MakeClientTest(unittest.TestCase):
    def test_no_credentials_is_refused_before_any_call(self):
        session = mock.Mock()
        session.get_credentials.return_value = None
        with mock.patch('pipeline.llm.bedrock.load_dotenv'), mock.patch(
            'pipeline.llm.bedrock.boto3.session.Session', return_value=session
        ):
            with self.assertRaises(NoAWSCredentials):
                make_client()
        session.client.assert_not_called()


class PromptsTest(unittest.TestCase):
    def test_fill_template_fills_and_refuses_a_missing_value(self):
        self.assertEqual(fill_template('a {x} b', x='1'), 'a 1 b')
        with self.assertRaises(KeyError):
            fill_template('a {x} {y}', x='1')

    def test_a_value_with_braces_is_not_parsed(self):
        self.assertEqual(fill_template('a {x}', x='{y}'), 'a {y}')

    def test_load_prompt_strips(self):
        text = load_prompt(PROMPTS_DIR, 'system.md')
        self.assertEqual(text, text.strip())
        self.assertTrue(text)


if __name__ == '__main__':
    unittest.main()
