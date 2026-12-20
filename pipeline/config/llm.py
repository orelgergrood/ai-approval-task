"""The model and the call settings every stage shares."""

from __future__ import annotations

# Which API the stages call: 'bedrock' or 'anthropic'. Change only this line to switch.
PROVIDER = 'anthropic'

BEDROCK_REGION = 'us-east-1'
BEDROCK_READ_TIMEOUT_S = 300
BEDROCK_MODEL_ID = 'us.anthropic.claude-sonnet-4-6'

# Anthropic id. Keep a model that accepts a forced tool.
ANTHROPIC_MODEL_ID = 'claude-sonnet-4-6'
ANTHROPIC_TIMEOUT_S = 300
# True = the API guarantees the tool input matches the schema (strict tool use).
ANTHROPIC_STRICT_TOOLS = True
# Strict mode allows at most 16 union-typed and 24 optional properties per request, and
# the fact tools have optional properties (a fact not stated is left out), so they run
# non-strict; their output is validated against the schema in code.
FACT_TOOLS_STRICT = False

MODEL_IDS = {'bedrock': BEDROCK_MODEL_ID, 'anthropic': ANTHROPIC_MODEL_ID}
MODEL_ID = MODEL_IDS[PROVIDER]
TEMPERATURE = 0.0
MAX_OUTPUT_TOKENS = 24000
