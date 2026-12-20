"""What every provider returns and raises: one reply shape, one call error."""

from __future__ import annotations

from dataclasses import dataclass


class CallError(RuntimeError):
    """A model call failed; the message names the provider, the model and the tool."""


@dataclass(frozen=True)
class LLMReply:
    tool_input: dict
    input_tokens: int
    output_tokens: int
    latency_s: float
