"""Stage 4: code decides two of the four criteria (tissue sampling recommended, no
clear contraindication), the model judges the other two, says whether each documented
contraindication concerns the requested procedure, and writes the finding and the
reason; code applies those verdicts and the decision rule and builds the final output."""

from __future__ import annotations

from pipeline.config.llm import MAX_OUTPUT_TOKENS, MODEL_ID, TEMPERATURE
from pipeline.llm.converse import LLMRequest
from pipeline.llm.provider import send
from pipeline.llm.validate import validate_tool_input
from pipeline.schemas.decision import DecisionResult
from pipeline.schemas.facts import DocumentFacts
from pipeline.schemas.merge import MergeResult

from .case_file import build_case_file, case_file_text
from .contraindications import contraindication_report
from .criteria import all_criteria, code_criteria, tissue_sampling
from .output import build_final_output
from .prompts.tool import TOOL_NAME, DecisionPrompts, tool_schema
from .rule import decide_status, final_reason, review_triggers


def build_request(case_file: dict, prompts: DecisionPrompts) -> LLMRequest:
    request = LLMRequest(
        model_id=MODEL_ID,
        system_prompt=prompts.system,
        user_text=case_file_text(case_file),
        tool_name=TOOL_NAME,
        tool_description=prompts.tool_description,
        input_schema=tool_schema(),
        max_tokens=MAX_OUTPUT_TOKENS,
        temperature=TEMPERATURE,
    )
    return request


def decide(
    results: list[DocumentFacts], merge: MergeResult, client, prompts: DecisionPrompts
) -> DecisionResult:
    settled_before = {'tissue_sampling_recommended': tissue_sampling(results)}
    case_file = build_case_file(results, merge, settled_before)
    request = build_request(case_file, prompts)
    reply = send(client, request)
    judged = validate_tool_input(reply.tool_input, request.input_schema, 'decision')
    links = judged['contraindication_links']
    decided_by_code = code_criteria(results, merge, links)
    criteria = all_criteria(decided_by_code, judged['criteria'])
    triggers = review_triggers(criteria, case_file['data_gate'])
    status = decide_status(triggers)
    reason = final_reason(status, triggers, judged['reason'])
    contraindications = contraindication_report(results, links)
    final = build_final_output(
        merge, criteria, judged['finding'], status, reason, contraindications
    )
    result = DecisionResult(
        final=final,
        case_file=case_file,
        input_tokens=reply.input_tokens,
        output_tokens=reply.output_tokens,
        latency_s=reply.latency_s,
    )
    return result
