"""Check a tool call's input against the schema the model was given. The model is
not forced to obey a schema, so a wrong type or a missing field must fail loudly
here instead of flowing into the decision."""

from __future__ import annotations

import jsonschema


class InvalidToolOutput(ValueError):
    """The model's tool input does not match its schema."""


def validate_tool_input(tool_input: dict, schema: dict, label: str) -> dict:
    try:
        jsonschema.validate(tool_input, schema)
    except jsonschema.ValidationError as error:
        where = '.'.join(str(part) for part in error.absolute_path) or '(root)'
        raise InvalidToolOutput(f'{label}: invalid value at {where}: {error.message[:200]}') from error
    return tool_input
