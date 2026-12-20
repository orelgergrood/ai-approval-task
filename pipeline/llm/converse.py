"""One Converse request with a forced tool, and its answer read back. The
request carries everything a stage chooses: its prompt, tool and schema."""

from __future__ import annotations

from dataclasses import dataclass

THINKING_OFF = {'thinking': {'type': 'disabled'}}


@dataclass(frozen=True)
class LLMRequest:
    model_id: str
    system_prompt: str
    user_text: str
    tool_name: str
    tool_description: str
    input_schema: dict
    max_tokens: int
    temperature: float
    # Anthropic strict tool use: the API compiles the schema into a grammar, which has
    # limits on union-typed and optional properties. A stage whose schema is large or
    # has optional properties turns it off and relies on `validate_tool_input`.
    strict: bool = True


def converse_arguments(request: LLMRequest) -> dict:
    """Keyword arguments for `client.converse`: the stage's one tool, forced."""
    tool_spec = {
        'toolSpec': {
            'name': request.tool_name,
            'description': request.tool_description,
            'inputSchema': {'json': request.input_schema},
        }
    }
    arguments = {
        'modelId': request.model_id,
        'system': [{'text': request.system_prompt}],
        'messages': [{'role': 'user', 'content': [{'text': request.user_text}]}],
        'inferenceConfig': {
            'maxTokens': request.max_tokens,
            'temperature': request.temperature,
        },
        'toolConfig': {
            'tools': [tool_spec],
            'toolChoice': {'tool': {'name': request.tool_name}},
        },
        'additionalModelRequestFields': THINKING_OFF,
    }
    return arguments


def tool_input(response: dict, tool_name: str) -> dict:
    """The input of the forced tool call in a Converse response."""
    content = response['output']['message']['content']
    for block in content:
        if 'toolUse' in block and block['toolUse']['name'] == tool_name:
            found = block['toolUse']['input']
            return found
    raise ValueError(
        f'the reply has no {tool_name} call (stop reason {response.get("stopReason")!r})'
    )
