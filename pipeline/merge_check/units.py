"""Put height and weight, extracted as printed with their unit, into cm and kg
before documents are merged and compared. Extraction never converts; this does.
A height printed as feet and inches (5'4") is kept as text by extraction and parsed here."""

from __future__ import annotations

import re

from pipeline.config.merge_check import BODY_MEASURES

HEIGHT_TEXT_FIELD = 'height_text'
HEIGHT_CM_FIELD = 'height_cm'
CM_PER_INCH = 2.54
INCHES_PER_FOOT = 12
HEIGHT_DECIMALS = 1

# Prime or apostrophe-like marks after the feet, double-prime-like marks (or two
# apostrophes) after the inches. Whitespace is optional around every part.
FEET_MARKS = '\'\u2019\u2018\u2032\u00b4`'
INCH_MARKS = '"\u201d\u201c\u2033\u00a8'
FEET_INCHES = re.compile(
    rf'\s*(?P<feet>[0-9]+)\s*[{FEET_MARKS}]\s*(?P<inches>[0-9]+(?:\.[0-9]+)?)\s*'
    rf'(?:[{INCH_MARKS}]|[{FEET_MARKS}]{{2}})\s*'
)


def convert_measure(value, unit, factors: dict, decimals: int):
    """The value in the target unit; None when the value or a known unit is missing."""
    if value is None or unit not in factors:
        return None
    converted = round(value * factors[unit], decimals)
    return converted


def feet_inches_to_cm(text):
    """Centimeters for a height written as feet and inches (5'4", 5' 4", 5′4″);
    None when the text is missing, is not that notation or has 12 or more inches."""
    if not isinstance(text, str):
        return None
    found = FEET_INCHES.fullmatch(text)
    if found is None:
        return None
    feet = int(found.group('feet'))
    inches = float(found.group('inches'))
    if inches >= INCHES_PER_FOOT:
        return None
    centimeters = round((feet * INCHES_PER_FOOT + inches) * CM_PER_INCH, HEIGHT_DECIMALS)
    return centimeters


def with_metric_body(facts: dict) -> dict:
    """A copy of one document's facts where the printed height/weight value and unit
    fields are replaced by height_cm and weight_kg (the document's own facts are
    left as extracted). A height written as feet and inches is parsed from
    height_text; height_text itself is not kept in the copy, so its wording is
    never compared between documents."""
    derived = dict(facts)
    for value_field, unit_field, target, factors, decimals in BODY_MEASURES:
        if value_field in facts:
            derived[target] = convert_measure(
                derived.pop(value_field), derived.pop(unit_field, None), factors, decimals
            )
    height_text = derived.pop(HEIGHT_TEXT_FIELD, None)
    parsed_height = feet_inches_to_cm(height_text)
    if parsed_height is not None:
        derived[HEIGHT_CM_FIELD] = parsed_height
    return derived
