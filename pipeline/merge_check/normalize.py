"""Put the same fact written two ways into one form before documents are compared,
so a different spelling is not reported as a contradiction."""

from __future__ import annotations

import re

NAME_NOISE = {'md', 'do', 'dr', 'phd', 'rn', 'np', 'jr', 'sr', 'ii', 'iii', 'mr', 'mrs', 'ms'}
LUNG_RADS = re.compile(r'\b([0-4])\s*([abx])?\b', re.IGNORECASE)


def normalize_lung_rads(value) -> str:
    """"Category 4B" and "4b" are "4B"."""
    match = LUNG_RADS.search(str(value))
    if match is None:
        return str(value).casefold().strip()
    category = f'{match.group(1)}{(match.group(2) or "").upper()}'
    return category


def normalize_name(value) -> str:
    """First and last name only: "JOHNSON, MARGARET A.", "Margaret Johnson" and
    "Margaret A. Johnson, MD" are "margaret johnson"."""
    text = str(value)
    if ',' in text:
        last, _, rest = text.partition(',')
        text = f'{rest} {last}'
    words = re.findall(r'[^\W\d_]+', text.casefold())
    kept = [word for word in words if len(word) > 1 and word not in NAME_NOISE]
    if not kept:
        return ''
    name = kept[0] if len(kept) == 1 else f'{kept[0]} {kept[-1]}'
    return name


NORMALIZERS = {'lung_rads': normalize_lung_rads, 'person_name': normalize_name}
