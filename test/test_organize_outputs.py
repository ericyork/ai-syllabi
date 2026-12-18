import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import BadZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'bin'))
from organize_outputs import publish, refresh, rotate_runs


class OutputTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.reports = self.root / 'reports'
        self.reports.mkdir()

    def run_files(self, day, paired=True):
        suffix = f'_dec-{day}-26_1-03pm' if day else ''
        manifest = self.reports / f'syllabus-extraction-F26{suffix}.json'
        manifest.write_text(json.dumps(dict(semester='F26', timestamp=str(day), intake='intake')))
        pair = self.reports / f'reconciliation-F26{suffix}.json'
        if paired:
            pair.write_text('{}')
        return manifest, pair

    def test_rotation(self):
        baseline = self.run_files(0)
        old = self.run_files(10)
        pinned = self.run_files(11)
        complete = self.run_files(12)
        partial, _ = self.run_files(13, False)
        notes = self.reports / 'validation/F26'
        notes.mkdir(parents=True)
        (notes / 'notes.md').write_text(pinned[0].name)
        for _ in range(2):
            rotate_runs('F26', self.root)
            for path in (*baseline, *pinned, *complete, partial):
                self.assertTrue(path.is_file())
            for path in old:
                self.assertFalse(path.exists())
                self.assertTrue((self.reports / 'archive/F26/runs' / path.name).is_file())

    def test_shortcut_updates_and_protects_regular_files(self):
        folder = self.root / 'cannonicalF26'
        folder.mkdir()
        source = folder / 'coverageF26_dec-17-26_1-02pm.md'
        source.write_text('First')
        refresh('F26', self.root)
        link = self.root / 'outputs/F26' / source.name
        self.assertTrue(link.samefile(source))
        source = source.rename(folder / 'coverageF26_dec-17-26_1-03pm.md')
        refresh('F26', self.root)
        self.assertFalse(link.is_symlink())
        link = link.parent / source.name
        self.assertTrue(link.samefile(source))
        link.unlink()
        link.write_text('My own file')
        with self.assertRaises(FileExistsError):
            refresh('F26', self.root)
        self.assertEqual(link.read_text(), 'My own file')

    def test_merged_coverage_rotation(self):
        from coverage_report import publish_coverage
        from types import SimpleNamespace
        folder = self.root / 'cannonicalF26'
        folder.mkdir()
        previous = folder / 'coursesF26reconciled.md'
        previous.write_text('Old technical report')
        outputs = self.root / 'outputs/F26'
        outputs.mkdir(parents=True)
        (outputs/'Coverage.md').symlink_to(previous)
        rows = [SimpleNamespace(course='ECON 1010', unit='Economics Department')]
        result = dict(semester='Fall26', eligible_syllabi=0, confirmed_workday_sections=[],
                      copy_status={'yes': 0, 'no': 1})
        for minute in ('01', '02'):
            stamp = f'dec-18-26_1-{minute}pm'
            current = publish_coverage(folder, 'F26', rows, result, stamp)
            refresh('F26', self.root)
            self.assertEqual(list(outputs.glob('*.md')), [outputs/current.name])
            self.assertEqual(list(folder.glob('*.md')), [current])
            text = current.read_text()
            self.assertIn('Economics (ECON) (0/1)', text)
            self.assertIn('**Departments not reporting:** None', text)
            self.assertLess(text.index('## Reported-No Syllabi Found'), text.index('## Snapshot'))
            self.assertTrue(text.endswith(f'---\n\nUpdated: {stamp}\n'))
        self.assertEqual(len(list((folder/'archived-reports').glob('*.md'))), 2)

    def test_invalid_workbook_does_not_publish(self):
        bad = self.root / 'broken.xlsx'
        bad.write_text('incomplete')
        with self.assertRaises(BadZipFile):
            publish('F26', 'Policy sample.xlsx', bad, self.root)
        self.assertFalse((self.root / 'outputs').exists())
