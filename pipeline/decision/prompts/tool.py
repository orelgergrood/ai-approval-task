"""The decision tool: name, prompt version, the four APPROVE criteria (two decided
by code, two by the model), the JSON schema of the model's part (its two criteria, its
reading of each documented contraindication, the finding and the reason) and the prompt
texts."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pipeline.llm.prompts import load_prompt
from pipeline.schemas.decision import APPLIES, DOES_NOT_APPLY, UNCLEAR

PROMPTS_DIR = Path(__file__).resolve().parent
TOOL_NAME = 'record_decision_criteria'
# Bump on any change to the prompt files or the schema below.
PROMPT_VERSION = 'decision-4'

CRITERIA = {
    'suspicious_nodule_requires_workup': 'A suspicious nodule exists that requires workup.',
    'tissue_sampling_recommended': 'A medical recommendation for tissue sampling is documented.',
    'procedure_matches_findings_and_patient': (
        "The requested procedure fits the findings (location, size) and the patient's condition."
    ),
    'no_clear_contraindication': (
        'The pre-procedure tests (labs, coagulation, pulmonary function) and the documents show '
        'no clear contraindication to the requested procedure.'
    ),
}
# The criteria the model judges; code decides the others (decision/criteria.py), the
# contraindication one from the model's verdicts in `contraindication_links`.
MODEL_CRITERIA = (
    'suspicious_nodule_requires_workup',
    'procedure_matches_findings_and_patient',
)


def tool_schema() -> dict:
    judgment = {
        'type': 'object',
        'additionalProperties': False,
        'required': ['met', 'evidence'],
        'properties': {
            'met': {'type': 'boolean'},
            'evidence': {
                'type': 'string',
                'description': 'One sentence citing the document numbers it rests on.',
            },
        },
    }
    criteria = {
        'type': 'object',
        'additionalProperties': False,
        'required': list(MODEL_CRITERIA),
        'properties': {
            name: {**judgment, 'description': CRITERIA[name]} for name in MODEL_CRITERIA
        },
    }
    link = {
        'type': 'object',
        'additionalProperties': False,
        'required': ['id', 'verdict', 'reason'],
        'properties': {
            'id': {'type': 'string', 'description': 'The id of the documented contraindication.'},
            'verdict': {
                'type': 'string',
                'enum': [APPLIES, DOES_NOT_APPLY, UNCLEAR],
                'description': (
                    'applies: it concerns the requested procedure or a component of it. '
                    'does_not_apply: it concerns a different procedure or approach. '
                    'unclear: the documents do not allow telling.'
                ),
            },
            'reason': {'type': 'string', 'description': 'One sentence.'},
        },
    }
    links = {
        'type': 'array',
        'items': link,
        'description': (
            'One entry for every documented contraindication in contraindication_review; '
            'an empty list when there are none.'
        ),
    }
    schema = {
        'type': 'object',
        'additionalProperties': False,
        'required': ['criteria', 'contraindication_links', 'finding', 'reason'],
        'properties': {
            'criteria': criteria,
            'contraindication_links': links,
            'finding': {
                'type': 'string',
                'description': 'Short phrase naming the main clinical finding.',
            },
            'reason': {
                'type': 'string',
                'description': 'Two to three sentences explaining the recommendation.',
            },
        },
    }
    return schema


@dataclass(frozen=True)
class DecisionPrompts:
    system: str
    tool_description: str
    version: str


def load_decision_prompts() -> DecisionPrompts:
    prompts = DecisionPrompts(
        system=load_prompt(PROMPTS_DIR, 'system.md'),
        tool_description=load_prompt(PROMPTS_DIR, 'tool_description.md'),
        version=PROMPT_VERSION,
    )
    return prompts
