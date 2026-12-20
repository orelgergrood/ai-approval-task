"""Reference ranges as a lab prints them ("11.0-13.5", "<1.2", ">60") and a value
tested against one."""

from __future__ import annotations

import re

NUMBER = r'(\d+(?:\.\d+)?)'
BETWEEN = re.compile(rf'^\s*{NUMBER}\s*[-–—]\s*{NUMBER}')
BELOW = re.compile(rf'^\s*(?:<=?|≤)\s*{NUMBER}')
ABOVE = re.compile(rf'^\s*(?:>=?|≥)\s*{NUMBER}')


def parse_range(text) -> tuple[float | None, float | None] | None:
    """(low, high), either may be None for an open end; None when not a range."""
    if not isinstance(text, str):
        return None
    between = BETWEEN.match(text)
    if between:
        bounds = (float(between.group(1)), float(between.group(2)))
        return bounds
    below = BELOW.match(text)
    if below:
        bounds = (None, float(below.group(1)))
        return bounds
    above = ABOVE.match(text)
    if above:
        bounds = (float(above.group(1)), None)
        return bounds
    return None


def within_range(value: float, bounds: tuple[float | None, float | None]) -> bool:
    low, high = bounds
    inside = (low is None or value >= low) and (high is None or value <= high)
    return inside
