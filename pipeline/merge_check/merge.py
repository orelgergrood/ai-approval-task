"""Merge the facts of the documents into one record, each field from its most
trusted document, remembering where it came from."""

from __future__ import annotations

from pipeline.config.merge_check import (
    COAGULATION_LAB_FLAG,
    COAGULATION_NOTE_FLAG,
    COAGULATION_TESTS,
    LAB_REPORT,
    SOURCE_PRIORITY,
)
from pipeline.schemas.facts import DocumentFacts
from pipeline.schemas.merge import ABNORMAL, NORMAL, MergedField

from .ranges import parse_range, within_range
from .units import with_metric_body


def facts_by_doc(results: list[DocumentFacts]) -> dict[int, dict]:
    """Each document's facts, with height and weight converted to cm and kg."""
    by_doc = {result.doc_id: with_metric_body(result.facts) for result in results}
    return by_doc


def is_stated(value) -> bool:
    """A document states a value; null, an empty text and an empty list do not."""
    stated = value is not None and value != '' and value != []
    return stated


def _flag_status(by_doc: dict[int, dict], source: tuple[int, str]) -> str | None:
    doc_id, field = source
    value = by_doc.get(doc_id, {}).get(field)
    if value is None:
        return None
    status = NORMAL if value else ABNORMAL
    return status


def _status_from_values(lab: dict) -> str | None:
    """The lab's coagulation numbers against the ranges it prints; None when no
    test has both a value and a range."""
    inside = []
    for value_field, range_field in COAGULATION_TESTS:
        value = lab.get(value_field)
        bounds = parse_range(lab.get(range_field))
        if value is not None and bounds is not None:
            inside.append(within_range(value, bounds))
    if not inside:
        return None
    status = NORMAL if all(inside) else ABNORMAL
    return status


def _coagulation_status(by_doc: dict[int, dict]) -> MergedField | None:
    by_values = _status_from_values(by_doc.get(LAB_REPORT, {}))
    lab_flag = _flag_status(by_doc, COAGULATION_LAB_FLAG)
    note_flag = _flag_status(by_doc, COAGULATION_NOTE_FLAG)
    if by_values == ABNORMAL:
        chosen = (ABNORMAL, LAB_REPORT)
    elif lab_flag is not None:
        chosen = (lab_flag, COAGULATION_LAB_FLAG[0])
    elif by_values is not None:
        chosen = (by_values, LAB_REPORT)
    elif note_flag is not None:
        chosen = (note_flag, COAGULATION_NOTE_FLAG[0])
    else:
        return None
    merged = MergedField(chosen[0], chosen[1], [])
    return merged


def merge_facts(by_doc: dict[int, dict]) -> dict[str, MergedField]:
    merged = {}
    for field, order in SOURCE_PRIORITY.items():
        stating = [d for d in order if is_stated(by_doc.get(d, {}).get(field))]
        if stating:
            merged[field] = MergedField(by_doc[stating[0]][field], stating[0], stating[1:])
    coagulation = _coagulation_status(by_doc)
    if coagulation is not None:
        merged['coagulation_status'] = coagulation
    return merged
