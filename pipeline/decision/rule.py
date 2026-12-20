"""The decision rule, in code: APPROVE only when every criterion is met, no
critical field contradicts and no required field is missing; otherwise
MANUAL_REVIEW. There is no rejection scenario."""

from __future__ import annotations

from pipeline.schemas.decision import APPROVE, MANUAL_REVIEW


def review_triggers(criteria: dict, gate: dict) -> list[str]:
    """Everything that keeps the request from APPROVE."""
    triggers = [f'criterion not met: {name}' for name, c in criteria.items() if not c['met']]
    triggers += [f'critical contradiction in {f}' for f in gate['critical_contradictions']]
    triggers += [f'missing required field {f}' for f in gate['missing_required']]
    return triggers


def decide_status(triggers: list[str]) -> str:
    status = MANUAL_REVIEW if triggers else APPROVE
    return status


def final_reason(status: str, triggers: list[str], model_reason: str) -> str:
    """The model's reason as is for APPROVE; for MANUAL_REVIEW the triggers first."""
    if status == APPROVE:
        return model_reason
    reason = f'Manual review required ({"; ".join(triggers)}). {model_reason}'
    return reason
