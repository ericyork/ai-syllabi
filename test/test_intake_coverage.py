from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

BIN = Path(__file__).resolve().parents[1] / 'bin'
sys.path.insert(0, str(BIN))
from syllabus_metadata import filename_sections_after_course

intake = runpy.run_path(str(BIN/'syllabus-extraction.py'))


class IntakeCoverage(unittest.TestCase):
    def test_compact_section_labels(self):
        self.assertEqual(filename_sections_after_course('-Sec06&08-F26'), ['06', '08'])
        self.assertEqual(filename_sections_after_course('-Sec 1&2&3-F26'), ['1', '2', '3'])
        self.assertEqual(filename_sections_after_course('_Section2_F2026'), ['2'])
        self.assertEqual(filename_sections_after_course('-Sec2XW-F26'), [])
        self.assertEqual(filename_sections_after_course('-F26'), [])

    def test_extensionless_word_package(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, part in [('word', 'word/document.xml'), ('book', 'xl/workbook.xml')]:
                with ZipFile(root/name, 'w') as package:
                    package.writestr('[Content_Types].xml', '<Types/>')
                    package.writestr(part, '<document/>')
            items = {x['path']: x for x in intake['inventory'](root.iterdir(), root, [])}
            self.assertEqual(items['word']['status'], 'syllabus')
            self.assertEqual(items['word']['format'], '.docx')
            self.assertNotEqual(items['book']['status'], 'syllabus')

    def test_coverage_only_is_scoped_to_term_and_match(self):
        source = Path('course.pdf')
        for term, matches, kind, eligible in [
            ('Fall26', [{}], 'coverage_only', True),
            ('Fall26', [], 'coverage_only', False),
            ('Fall25', [{}], 'standard', True),
        ]:
            doc = {'metadata': {'Semester': term}, 'review_flags': [],
                   'metadata_evidence': {'directory_matches': matches}}
            intake['apply_document_policy'](doc, source, [], source, {'coverage_only_semester': 'Fall26'})
            self.assertEqual(doc['syllabus_type'], kind)
            self.assertEqual(doc['include_in_statistics'], eligible)
