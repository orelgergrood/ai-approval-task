"""Compare the same field across documents: every field that at least two
documents state, unless it is free text."""

from __future__ import annotations

from datetime import date

from pipeline.config.merge_check import (
    CRITICAL_FIELDS,
    DEFAULT_TOLERANCE,
    MINOR_FIELDS,
    NORMALIZED_AS,
    NOT_COMPARED,
)
from pipeline.schemas.merge import CRITICAL, MINOR, FieldComparison, MergedField

from .merge import is_stated
from .normalize import NORMALIZERS


def same_value(first, second, tolerance, normalize=None) -> bool:
    """Numbers within `tolerance`; text equal ignoring case, spaces and punctuation
    (after `normalize`, when given)."""
    if isinstance(first, (int, float)) and isinstance(second, (int, float)):
        close = abs(first - second) <= (tolerance or 0)
        return close
    if normalize is not None:
        first, second = normalize(first), normalize(second)
    squash = lambda value: ''.join(ch for ch in str(value).casefold() if ch.isalnum())
    equal = squash(first) == squash(second)
    return equal


def age_on(date_of_birth: str, on: str) -> int:
    born = date.fromisoformat(date_of_birth)
    day = date.fromisoformat(on)
    age = day.year - born.year - ((day.month, day.day) < (born.month, born.day))
    return age


def _age_note(merged: dict[str, MergedField]) -> str:
    birth = merged.get('date_of_birth')
    service = merged.get('requested_date_of_service')
    if birth is None or service is None:
        return 'The documents state different ages.'
    computed = age_on(birth.value, service.value)
    note = (
        f'The documents state different ages. From the date of birth {birth.value} '
        f'the age on {service.value} is {computed}.'
    )
    return note


def _difference_note(values: dict[int, object]) -> str:
    stated = '; '.join(f'doc {doc}: {value}' for doc, value in values.items())
    note = f'The documents state different values ({stated}).'
    return note


def _scalar_fields(by_doc: dict[int, dict]) -> dict[str, int]:
    """field -> how many documents state it as a single value."""
    counts = {}
    for facts in by_doc.values():
        for field, value in facts.items():
            if is_stated(value) and not isinstance(value, (list, dict)):
                counts[field] = counts.get(field, 0) + 1
    return counts


def compared_fields(by_doc: dict[int, dict]) -> list[tuple[str, str, float | None]]:
    """(field, severity, tolerance): the configured fields first, then every other
    field that two documents state."""
    counts = _scalar_fields(by_doc)
    configured = [*CRITICAL_FIELDS, *MINOR_FIELDS]
    others = [f for f in counts if f not in configured and f not in NOT_COMPARED]
    fields = []
    for field in [*configured, *others]:
        if counts.get(field, 0) < 2:
            continue
        severity = CRITICAL if field in CRITICAL_FIELDS else MINOR
        tolerance = {**MINOR_FIELDS, **CRITICAL_FIELDS}.get(field, DEFAULT_TOLERANCE)
        fields.append((field, severity, tolerance))
    return fields


def compare_fields(
    by_doc: dict[int, dict], merged: dict[str, MergedField]
) -> list[FieldComparison]:
    comparisons = []
    for field, severity, tolerance in compared_fields(by_doc):
        values = {d: f[field] for d, f in by_doc.items() if is_stated(f.get(field))}
        normalize = NORMALIZERS.get(NORMALIZED_AS.get(field))
        first = next(iter(values.values()))
        consistent = all(same_value(first, v, tolerance, normalize) for v in values.values())
        note = ''
        if not consistent:
            note = _age_note(merged) if field == 'age_years' else _difference_note(values)
        comparisons.append(FieldComparison(field, severity, consistent, values, note))
    return comparisons
