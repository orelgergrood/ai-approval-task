"""The one place that picks the API: `PROVIDER` in `config/llm.py` decides which
client is made and which `send` answers."""

from __future__ import annotations

from pipeline.config.llm import PROVIDER

from . import anthropic_api, bedrock
from .converse import LLMRequest
from .reply import LLMReply

PROVIDERS = {'bedrock': bedrock, 'anthropic': anthropic_api}


def make_client(provider: str = PROVIDER):
    """A client for the chosen provider."""
    client = PROVIDERS[provider].make_client()
    return client


def send(client, request: LLMRequest, provider: str = PROVIDER) -> LLMReply:
    """One call through the chosen provider."""
    reply = PROVIDERS[provider].send(client, request)
    return reply
