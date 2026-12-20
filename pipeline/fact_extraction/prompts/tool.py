"""The fact-extraction tools: one tool per document type, all built the same way.
Only the tool name, the field list and the document title differ between them."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pipeline.llm.prompts import load_prompt

from .fields import FIELDS

PROMPTS_DIR = Path(__file__).resolve().parent
# Bump on any change to the prompt files or the fields.
PROMPT_VERSION = 'fact-extraction-5'

TOOL_NAMES = {
    1: 'record_prior_auth_request_facts',
    2: 'record_clinical_notes_facts',
    3: 'record_ct_chest_report_facts',
    4: 'record_laboratory_results_facts',
    5: 'record_pulmonary_function_facts',
}


def tool_name(doc_id: int) -> str:
    """The name of the tool of one document type."""
    name = TOOL_NAMES[doc_id]
    return name


def tool_schema(doc_id: int) -> dict:
    """The schema of the tool of one document type: plain-typed properties, none
    required (a fact the document does not state is left out)."""
    schema = {
        'type': 'object',
        'additionalProperties': False,
        'properties': FIELDS[doc_id],
    }
    return schema


@dataclass(frozen=True)
class FactExtractionPrompts:
    system: str
    tool_description: str
    user_message: str
    version: str


def load_fact_prompts() -> FactExtractionPrompts:
    prompts = FactExtractionPrompts(
        system=load_prompt(PROMPTS_DIR, 'system.md'),
        tool_description=load_prompt(PROMPTS_DIR, 'tool_description.md'),
        user_message=load_prompt(PROMPTS_DIR, 'user_message.md'),
        version=PROMPT_VERSION,
    )
    return prompts
