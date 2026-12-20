"""The Anthropic layer with stand-in clients: request shape, tool reading, error
translation, the missing-key refusal and the provider switch."""

from __future__ import annotations

import dataclasses
import unittest
from unittest import mock

import anthropic
import httpx

from pipeline.llm import provider
from pipeline.llm.anthropic_api import (
    NoAnthropicKey,
    make_client,
    messages_arguments,
    send,
    tool_input,
)
from pipeline.llm.converse import LLMRequest
from pipeline.llm.reply import CallError

from .stand_ins import (
    FailingAnthropicClient,
    StubAnthropicClient,
    StubClient,
    messages_reply,
)

REQUEST = LLMRequest(
    model_id='claude-sonnet-4-6',
    system_prompt='instructions',
    user_text='the document',
    tool_name='record_x',
    tool_description='records x',
    input_schema={'type': 'object'},
    max_tokens=100,
    temperature=0.0,
)


class MessagesArgumentsTest(unittest.TestCase):
    def setUp(self):
        self.arguments = messages_arguments(REQUEST, strict=True)

    def test_the_tool_is_the_only_one_and_is_forced(self):
        self.assertEqual(len(self.arguments['tools']), 1)
        self.assertEqual(self.arguments['tools'][0]['name'], 'record_x')
        self.assertEqual(self.arguments['tool_choice'], {'type': 'tool', 'name': 'record_x'})

    def test_the_schema_is_sent_as_is_and_strict(self):
        tool = self.arguments['tools'][0]
        self.assertEqual(tool['input_schema'], {'type': 'object'})
        self.assertIs(tool['strict'], True)

    def test_strict_can_be_turned_off(self):
        tool = messages_arguments(REQUEST, strict=False)['tools'][0]
        self.assertIs(tool['strict'], False)

    def test_a_request_can_ask_for_a_non_strict_tool(self):
        request = dataclasses.replace(REQUEST, strict=False)
        tool = messages_arguments(request)['tools'][0]
        self.assertIs(tool['strict'], False)

    def test_prompt_text_and_settings_are_sent(self):
        self.assertEqual(self.arguments['system'], 'instructions')
        self.assertEqual(self.arguments['messages'][0]['content'], 'the document')
        self.assertEqual(self.arguments['max_tokens'], 100)

    def test_thinking_and_sampling_parameters_are_not_sent(self):
        for name in ('thinking', 'temperature', 'top_p', 'top_k'):
            self.assertNotIn(name, self.arguments)


class ToolInputTest(unittest.TestCase):
    def test_reads_the_tool_input(self):
        reply = messages_reply('record_x', {'a': 1})
        self.assertEqual(tool_input(reply, 'record_x'), {'a': 1})

    def test_a_text_reply_is_an_error(self):
        with self.assertRaises(ValueError):
            tool_input(messages_reply(None), 'record_x')

    def test_another_tool_is_an_error(self):
        with self.assertRaises(ValueError):
            tool_input(messages_reply('other', {}), 'record_x')


class SendTest(unittest.TestCase):
    def test_returns_tool_input_and_usage(self):
        client = StubAnthropicClient(lambda arguments: {'a': 1})
        reply = send(client, REQUEST)
        self.assertEqual(reply.tool_input, {'a': 1})
        self.assertEqual((reply.input_tokens, reply.output_tokens), (1000, 200))
        self.assertEqual(len(client.calls), 1)

    def test_an_api_error_names_the_model_and_the_tool(self):
        error = anthropic.APIConnectionError(
            request=httpx.Request('POST', 'https://api.anthropic.com/v1/messages')
        )
        with self.assertRaises(CallError) as caught:
            send(FailingAnthropicClient(error), REQUEST)
        message = str(caught.exception)
        for part in ('Anthropic', REQUEST.model_id, 'record_x'):
            self.assertIn(part, message)


class MakeClientTest(unittest.TestCase):
    def test_no_key_is_refused_before_any_client_is_made(self):
        with mock.patch('pipeline.llm.anthropic_api.load_dotenv'), mock.patch.dict(
            'os.environ', {}, clear=True
        ), mock.patch('pipeline.llm.anthropic_api.anthropic.Anthropic') as constructor:
            with self.assertRaises(NoAnthropicKey):
                make_client()
        constructor.assert_not_called()


class ProviderTest(unittest.TestCase):
    def test_anthropic_goes_to_the_messages_api(self):
        client = StubAnthropicClient(lambda arguments: {'a': 1})
        reply = provider.send(client, REQUEST, provider='anthropic')
        self.assertEqual(reply.tool_input, {'a': 1})

    def test_bedrock_goes_to_converse(self):
        client = StubClient(lambda arguments: {'b': 2})
        reply = provider.send(client, REQUEST, provider='bedrock')
        self.assertEqual(reply.tool_input, {'b': 2})

    def test_an_unknown_provider_is_refused(self):
        with self.assertRaises(KeyError):
            provider.send(None, REQUEST, provider='other')


if __name__ == '__main__':
    unittest.main()
