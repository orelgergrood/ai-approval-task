"""Stage 1 on the five supplied PDFs (no model involved), and the file-name numbering."""

from __future__ import annotations

import unittest

from pipeline.config.paths import DATA_DIR
from pipeline.notebook_views.stage1 import ANCHORS
from pipeline.text_extraction.pdf_reader import UnnumberedFile, doc_id_from_name, table_text
from pipeline.text_extraction.stage import extract_text


class TextExtractionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = extract_text(DATA_DIR)

    def test_five_documents_in_order(self):
        self.assertEqual([d.doc_id for d in self.text.documents], [1, 2, 3, 4, 5])

    def test_each_document_is_the_type_its_file_is(self):
        names = {d.doc_id: d.doc_name for d in self.text.documents}
        for doc_id, name in names.items():
            self.assertTrue(name.startswith(f'0{doc_id}_'), (doc_id, name))

    def test_page_counts_match_the_pages(self):
        for document in self.text.documents:
            pages = self.text.pages_of(document.doc_id)
            self.assertEqual(len(pages), document.page_count)
            self.assertEqual([p.page_number for p in pages], list(range(1, document.page_count + 1)))

    def test_no_page_is_empty(self):
        for page in self.text.pages:
            self.assertGreater(len(page.text.strip()), 100, (page.doc_id, page.page_number))

    def test_each_page_names_its_document(self):
        names = {d.doc_id: d.doc_name for d in self.text.documents}
        for page in self.text.pages:
            self.assertEqual(page.doc_name, names[page.doc_id])

    def test_the_anchors_stage_2_needs_are_present(self):
        for doc_id, anchors in ANCHORS.items():
            full = ' '.join(p.text for p in self.text.pages_of(doc_id)).lower()
            for anchor in anchors:
                self.assertIn(anchor.lower(), full, (doc_id, anchor))


class TableTextTest(unittest.TestCase):
    def test_one_line_per_row_with_cells_separated(self):
        rows = [['Test', 'Result'], ['HbA1c', '7.2 %']]
        self.assertEqual(table_text(rows), 'Test | Result\nHbA1c | 7.2 %\n')

    def test_empty_cells_are_kept_and_whitespace_is_collapsed(self):
        rows = [['Drug\nname', None, ' 5  mg ']]
        self.assertEqual(table_text(rows), 'Drug name |  | 5 mg\n')


class DocIdFromNameTest(unittest.TestCase):
    def test_the_number_prefix_is_the_document_id(self):
        self.assertEqual(doc_id_from_name('03_imaging_report.pdf'), 3)

    def test_a_name_without_a_number_is_refused(self):
        with self.assertRaises(UnnumberedFile) as caught:
            doc_id_from_name('menu.pdf')
        self.assertIn('menu.pdf', str(caught.exception))


if __name__ == '__main__':
    unittest.main()
