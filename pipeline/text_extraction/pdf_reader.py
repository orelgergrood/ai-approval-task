"""Read one native-text PDF: the text of each page, and the records built from it."""

from __future__ import annotations

import re
from pathlib import Path

import pymupdf

from pipeline.schemas.documents import Document, Page


class NoTextLayer(ValueError):
    """The PDF has no extractable text (a scan): the pipeline reads native text only."""


class UnnumberedFile(ValueError):
    """The file name does not start with the document number (01_..., 02_...)."""


def doc_id_from_name(file_name: str) -> int:
    match = re.match(r'(\d+)_', file_name)
    if match is None:
        raise UnnumberedFile(f'{file_name} must start with its document number, e.g. 01_')
    doc_id = int(match.group(1))
    return doc_id


CELL_SEPARATOR = ' | '


def table_text(rows: list[list[str | None]]) -> str:
    """One line per table row, cells joined by ' | '."""
    lines = [
        CELL_SEPARATOR.join(' '.join((cell or '').split()) for cell in row) for row in rows
    ]
    text = '\n'.join(lines) + '\n'
    return text


def _in_any_box(block: tuple, boxes: list[pymupdf.Rect]) -> bool:
    """Whether the centre of a text block lies inside one of the boxes."""
    centre = pymupdf.Point((block[0] + block[2]) / 2, (block[1] + block[3]) / 2)
    inside = any(box.contains(centre) for box in boxes)
    return inside


def page_text(page: pymupdf.Page) -> str:
    """The page text, with each ruled table written as rows in place of its flat words."""
    tables = page.find_tables().tables
    if not tables:
        return page.get_text()
    table_boxes = [pymupdf.Rect(table.bbox) for table in tables]
    text_blocks = [block for block in page.get_text('blocks', sort=True) if block[6] == 0]
    outside = [
        (block[1], block[4])
        for block in text_blocks
        if not _in_any_box(block, table_boxes)
    ]
    inside = [(table.bbox[1], table_text(table.extract())) for table in tables]
    ordered = sorted(outside + inside, key=lambda part: part[0])
    text = ''.join(part for _, part in ordered)
    return text


def page_texts(path: Path) -> list[str]:
    with pymupdf.open(path) as pdf:
        texts = [page_text(page) for page in pdf]
    return texts


def build_records(file_name: str, doc_id: int, texts: list[str]) -> tuple[Document, list[Page]]:
    pages = [Page(doc_id, file_name, number, text) for number, text in enumerate(texts, start=1)]
    document = Document(doc_id, file_name, len(texts))
    return document, pages
