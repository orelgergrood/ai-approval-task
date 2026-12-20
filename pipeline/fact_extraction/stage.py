"""Stage 2: one tool-use call per document, returning the facts it states."""

from __future__ import annotations

from pipeline.config.llm import FACT_TOOLS_STRICT, MAX_OUTPUT_TOKENS, MODEL_ID, TEMPERATURE
from pipeline.llm.converse import LLMRequest
from pipeline.llm.prompts import fill_template
from pipeline.llm.provider import send
from pipeline.llm.validate import validate_tool_input
from pipeline.schemas.documents import Document, ExtractedText, Page
from pipeline.schemas.facts import DocumentFacts

from .prompts.fields import FIELDS, TITLES
from .prompts.tool import FactExtractionPrompts, tool_name, tool_schema


def pages_text(pages: list[Page]) -> str:
    """The pages of one document with a marker before each."""
    marked = [f'--- page {page.page_number} ---\n{page.text}' for page in pages]
    text = '\n\n'.join(marked)
    return text


def build_request(
    document: Document, pages: list[Page], prompts: FactExtractionPrompts
) -> LLMRequest:
    """The one request every document uses; only the tool, its schema, the title and
    the file name change from one document to the next."""
    title = TITLES[document.doc_id]
    user_text = fill_template(
        prompts.user_message,
        title=title,
        file_name=document.doc_name,
        pages=pages_text(pages),
    )
    request = LLMRequest(
        model_id=MODEL_ID,
        system_prompt=prompts.system,
        user_text=user_text,
        tool_name=tool_name(document.doc_id),
        tool_description=fill_template(prompts.tool_description, title=title),
        input_schema=tool_schema(document.doc_id),
        max_tokens=MAX_OUTPUT_TOKENS,
        temperature=TEMPERATURE,
        strict=FACT_TOOLS_STRICT,
    )
    return request


def stated_facts(tool_input: dict) -> dict:
    """What the tool call states: a null the model sent anyway is treated as left out."""
    stated = {field: value for field, value in tool_input.items() if value is not None}
    return stated


def all_fields(doc_id: int, stated: dict) -> dict:
    """The facts with every field of the document's schema, None where not stated,
    so the later stages always see the same keys."""
    facts = {field: stated.get(field) for field in FIELDS[doc_id]}
    return facts


def extract_facts(
    text: ExtractedText, client, prompts: FactExtractionPrompts
) -> list[DocumentFacts]:
    """The facts of every document, one call each."""
    results = []
    for document in text.documents:
        request = build_request(document, text.pages_of(document.doc_id), prompts)
        reply = send(client, request)
        stated = validate_tool_input(
            stated_facts(reply.tool_input), request.input_schema, f'document {document.doc_id} facts'
        )
        facts = all_fields(document.doc_id, stated)
        results.append(
            DocumentFacts(
                doc_id=document.doc_id,
                title=TITLES[document.doc_id],
                facts=facts,
                input_tokens=reply.input_tokens,
                output_tokens=reply.output_tokens,
                latency_s=reply.latency_s,
            )
        )
    return results
