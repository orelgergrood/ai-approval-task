"""Stage 1's result: one record per document and one per page."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Document:
    doc_id: int
    doc_name: str
    page_count: int


@dataclass(frozen=True)
class Page:
    doc_id: int
    doc_name: str
    page_number: int
    text: str


@dataclass(frozen=True)
class ExtractedText:
    documents: list[Document]
    pages: list[Page]

    def pages_of(self, doc_id: int) -> list[Page]:
        pages = [page for page in self.pages if page.doc_id == doc_id]
        return pages
