"""The Anthropic API client and one call with a forced tool: the key comes from
`.env`, no retry or re-ask layers."""

from __future__ import annotations

import os
import time

import anthropic
from dotenv import load_dotenv

from pipeline.config.llm import ANTHROPIC_STRICT_TOOLS, ANTHROPIC_TIMEOUT_S
from pipeline.config.paths import ENV_FILE

from .converse import LLMRequest
from .reply import CallError, LLMReply

KEY_NAME = 'ANTHROPIC_API_KEY'


class NoAnthropicKey(RuntimeError):
    """No Anthropic API key was found: no call is made."""


def make_client(timeout_s: int = ANTHROPIC_TIMEOUT_S):
    """An Anthropic client on the key in `.env` (ANTHROPIC_API_KEY). The timeout is
    explicit so a long output is not refused by the SDK; retries are off."""
    load_dotenv(ENV_FILE)
    api_key = os.environ.get(KEY_NAME)
    if not api_key:
        raise NoAnthropicKey(f'no Anthropic key found: set {KEY_NAME} in {ENV_FILE}')
    client = anthropic.Anthropic(api_key=api_key, timeout=timeout_s, max_retries=0)
    return client


def messages_arguments(request: LLMRequest, strict: bool | None = None) -> dict:
    """Keyword arguments for `client.messages.create`: the stage's one tool, forced.
    Strict tool use follows `request.strict` and the `ANTHROPIC_STRICT_TOOLS` switch
    (both must be on); an explicit `strict` argument overrides them.
    Thinking is not requested, so it stays off. No sampling parameters are sent
    (`request.temperature` is used by Bedrock only): the current API version rejects
    `temperature`, `top_p` and `top_k` with a 400."""
    use_strict = (request.strict and ANTHROPIC_STRICT_TOOLS) if strict is None else strict
    tool = {
        'name': request.tool_name,
        'description': request.tool_description,
        'input_schema': request.input_schema,
        'strict': use_strict,
    }
    arguments = {
        'model': request.model_id,
        'system': request.system_prompt,
        'messages': [{'role': 'user', 'content': request.user_text}],
        'max_tokens': request.max_tokens,
        'tools': [tool],
        'tool_choice': {'type': 'tool', 'name': request.tool_name},
    }
    return arguments


def tool_input(response, tool_name: str) -> dict:
    """The input of the forced tool call in a Messages response."""
    for block in response.content:
        if block.type == 'tool_use' and block.name == tool_name:
            found = block.input
            return found
    raise ValueError(
        f'the reply has no {tool_name} call (stop reason {response.stop_reason!r})'
    )


def send(client, request: LLMRequest) -> LLMReply:
    """One Messages call and its tool input."""
    started_at = time.monotonic()
    try:
        response = client.messages.create(**messages_arguments(request))
    except anthropic.APIError as error:
        raise CallError(
            f'Anthropic [{type(error).__name__}]: {error} '
            f'(model {request.model_id}, tool {request.tool_name})'
        ) from error
    latency_s = round(time.monotonic() - started_at, 1)
    reply = LLMReply(
        tool_input=tool_input(response, request.tool_name),
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
        latency_s=latency_s,
    )
    return reply
