"""Save and load a stage's result as JSON under `output/`."""

from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from pathlib import Path

from pipeline.schemas.decision import DecisionResult
from pipeline.schemas.facts import DocumentFacts


def _plain(value):
    if is_dataclass(value):
        plain = asdict(value)
        return plain
    raise TypeError(f'cannot save {type(value).__name__}')


def save_json(path: Path, value) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, indent=2, ensure_ascii=False, default=_plain)
    path.write_text(text, encoding='utf-8')
    return path


def load_json(path: Path):
    value = json.loads(path.read_text(encoding='utf-8'))
    return value


def load_document_facts(path: Path) -> list[DocumentFacts]:
    """Stage 2's saved result, as `save_json` wrote it."""
    results = [DocumentFacts(**record) for record in load_json(path)]
    return results


def load_decision(path: Path) -> DecisionResult:
    """Stage 4's saved result, as `save_json` wrote it."""
    result = DecisionResult(**load_json(path))
    return result
