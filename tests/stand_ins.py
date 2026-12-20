"""A stand-in for the Bedrock client: it answers `converse` with a raw Converse
response and records every call. Nothing here reaches AWS."""

from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace


def converse_reply(tool_name: str | None, tool_input: dict | None = None) -> dict:
    """A raw Converse response that calls `tool_name` with `tool_input`, or, with
    no tool name, answers in text without calling a tool."""
    block = (
        {'text': 'no tool'}
        if tool_name is None
        else {'toolUse': {'toolUseId': 't1', 'name': tool_name, 'input': tool_input}}
    )
    reply = {
        'output': {'message': {'role': 'assistant', 'content': [block]}},
        'stopReason': 'tool_use' if tool_name else 'end_turn',
        'usage': {'inputTokens': 1000, 'outputTokens': 200},
    }
    return reply


class StubClient:
    """`responder(arguments)` returns the tool input for each call."""

    def __init__(self, responder: Callable[[dict], dict]):
        self.responder = responder
        self.calls: list[dict] = []

    def converse(self, **arguments):
        self.calls.append(arguments)
        tool_name = arguments['toolConfig']['toolChoice']['tool']['name']
        reply = converse_reply(tool_name, self.responder(arguments))
        return reply


class FailingClient:
    def __init__(self, error: Exception):
        self.error = error

    def converse(self, **arguments):
        raise self.error


def messages_reply(tool_name: str | None, tool_input: dict | None = None) -> SimpleNamespace:
    """A Messages response that calls `tool_name` with `tool_input`, or, with no tool
    name, answers in text without calling a tool."""
    block = (
        SimpleNamespace(type='text', text='no tool')
        if tool_name is None
        else SimpleNamespace(type='tool_use', id='t1', name=tool_name, input=tool_input)
    )
    reply = SimpleNamespace(
        content=[block],
        stop_reason='tool_use' if tool_name else 'end_turn',
        usage=SimpleNamespace(input_tokens=1000, output_tokens=200),
    )
    return reply


class StubMessages:
    def __init__(self, owner: 'StubAnthropicClient'):
        self.owner = owner

    def create(self, **arguments):
        self.owner.calls.append(arguments)
        tool_name = arguments['tool_choice']['name']
        reply = messages_reply(tool_name, self.owner.responder(arguments))
        return reply


class StubAnthropicClient:
    """A stand-in for the Anthropic client: `messages.create` returns the tool input
    `responder(arguments)` gives and records every call. Nothing reaches the API."""

    def __init__(self, responder: Callable[[dict], dict]):
        self.responder = responder
        self.calls: list[dict] = []
        self.messages = StubMessages(self)


class FailingAnthropicClient:
    def __init__(self, error: Exception):
        self.messages = SimpleNamespace(create=self._raise)
        self.error = error

    def _raise(self, **arguments):
        raise self.error
