"""Load Markdown prompt files and fill templates from the loaded text."""

from __future__ import annotations

from pathlib import Path

PROMPT_ENCODING = 'utf-8'


def load_prompt(directory: Path, filename: str) -> str:
    path = directory / filename
    raw = path.read_text(encoding=PROMPT_ENCODING)
    text = raw.strip()
    return text


def fill_template(template: str, **context: object) -> str:
    """The template filled; a placeholder without a value raises KeyError."""
    filled = template.format_map(context)
    return filled
