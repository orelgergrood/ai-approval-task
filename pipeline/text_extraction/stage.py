"""Stage 1: the text of every PDF in a folder, page by page. The PDFs are native
English text, so plain `get_text()` is all it takes. The document number is the
numeric prefix of the file name (01_..., 02_...); the user supplies the right documents."""

from __future__ import annotations

from pathlib import Path

from pipeline.schemas.documents import ExtractedText

from .pdf_reader import NoTextLayer, build_records, doc_id_from_name, page_texts


def extract_text(data_dir: Path) -> ExtractedText:
    documents = []
    pages = []
    for path in sorted(data_dir.glob('*.pdf')):
        texts = page_texts(path)
        if not any(text.strip() for text in texts):
            raise NoTextLayer(f'{path.name} has no extractable text (a scan?)')
        doc_id = doc_id_from_name(path.name)
        document, document_pages = build_records(path.name, doc_id, texts)
        documents.append(document)
        pages.extend(document_pages)
    documents.sort(key=lambda document: document.doc_id)
    pages.sort(key=lambda page: (page.doc_id, page.page_number))
    extracted = ExtractedText(documents, pages)
    return extracted
