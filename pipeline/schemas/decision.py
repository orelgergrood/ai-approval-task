"""Stage 4's result: the required output plus what the call cost."""

from __future__ import annotations

from dataclasses import dataclass

APPROVE = 'APPROVE'
MANUAL_REVIEW = 'MANUAL_REVIEW'

JUDGED_BY_CODE = 'code'
JUDGED_BY_MODEL = 'model'

# What the documents say about contraindications (one state per document and one for the case).
DOCUMENTED = 'documented'
EXPLICITLY_NONE = 'explicitly_none'
NOT_ADDRESSED = 'not_addressed'

# The model's reading of one documented contraindication against the requested procedure.
APPLIES = 'applies'
DOES_NOT_APPLY = 'does_not_apply'
UNCLEAR = 'unclear'


@dataclass(frozen=True)
class DecisionResult:
    final: dict
    case_file: dict
    input_tokens: int
    output_tokens: int
    latency_s: float
