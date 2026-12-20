"""How the notebook shows stage 1: documents, anchor check and page text."""

from __future__ import annotations

import html

import pandas as pd

from pipeline.schemas.documents import ExtractedText

# Words each document must contain for stage 2 to have something to read.
ANCHORS = {
    1: ['Tracking #', 'CPT', 'ICD-10', 'Requested DOS', 'Facility', 'Lung-RADS', 'Brock'],
    2: ['MRN', 'PET-CT', 'ASSESSMENT', 'PLAN', 'Tissue Diagnosis', 'DLCO'],
    3: ['nodule', 'Lung-RADS', 'IMPRESSION', 'tissue sampling'],
    4: ['COAGULATION', 'INR', 'PTT', 'Platelet', 'No evidence of coagulopathy'],
    5: ['FEV1', 'DLCO', 'INTERPRETATION', 'bronchoscopic'],
}
GOOD = 'background:#d4edda'
BAD = 'background:#f8d7da'


def pages_frame(text: ExtractedText) -> pd.DataFrame:
    frame = pd.DataFrame(
        [
            {
                'doc_id': p.doc_id,
                'page_number': p.page_number,
                'chars': len(p.text),
                'preview': p.text.replace('\n', ' | ')[:140],
            }
            for p in text.pages
        ]
    )
    return frame


def documents_table(text: ExtractedText) -> pd.DataFrame:
    chars = pages_frame(text).groupby('doc_id')['chars'].sum()
    table = pd.DataFrame(
        [
            {
                'doc_id': d.doc_id,
                'doc_name': d.doc_name,
                'pages': d.page_count,
                'chars': int(chars[d.doc_id]),
            }
            for d in text.documents
        ]
    ).set_index('doc_id')
    return table


def anchor_check(text: ExtractedText):
    """Expected words per document: green when found, red when missing."""
    words = sorted({word for anchors in ANCHORS.values() for word in anchors})
    full = {
        d.doc_id: ' '.join(p.text for p in text.pages_of(d.doc_id)).lower()
        for d in text.documents
    }
    rows = {}
    for doc_id, anchors in ANCHORS.items():
        rows[doc_id] = {
            word: ('' if word not in anchors else '✓' if word.lower() in full[doc_id] else '✗ MISSING')
            for word in words
        }
    table = pd.DataFrame(rows).T
    styled = table.style.map(lambda v: BAD if 'MISSING' in v else GOOD if v == '✓' else '')
    return styled


def page_preview(text: ExtractedText) -> pd.DataFrame:
    preview = pages_frame(text)
    return preview


def text_html(text: ExtractedText) -> str:
    """The extracted text of every document, page by page, one collapsible block per document."""
    blocks = []
    for document in text.documents:
        pages = []
        for page in text.pages_of(document.doc_id):
            pages.append(
                f'<div style="margin:8px 0 2px;color:#666;font-size:12px">'
                f'page {page.page_number} of {document.page_count} · {len(page.text)} chars</div>'
                f'<pre style="white-space:pre-wrap;word-break:break-word;margin:0;padding:10px;'
                f'background:#f7f7f7;border:1px solid #ddd;border-radius:4px;'
                f'font-family:Menlo,Consolas,monospace;font-size:12px;line-height:1.45">'
                f'{html.escape(page.text)}</pre>'
            )
        blocks.append(
            f'<details style="margin:6px 0"><summary style="cursor:pointer;font-weight:600">'
            f'{document.doc_id}. {html.escape(document.doc_name)} ({document.page_count} pages)'
            f'</summary>{"".join(pages)}</details>'
        )
    return ''.join(blocks)


def page_text(text: ExtractedText, doc_id: int, page_number: int) -> str:
    for page in text.pages_of(doc_id):
        if page.page_number == page_number:
            return page.text
    raise KeyError(f'no page {page_number} in document {doc_id}')
