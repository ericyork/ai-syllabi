"""Maintain Finder shortcuts to verified products and rotate old run records."""
import argparse
import json
from os.path import relpath
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from output_archive import archive_file, generated_files

ROOT = Path(__file__).resolve().parents[1]


def shortcut(folder, name, source):
    source = source.resolve(strict=True)
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / name
    if dest.is_symlink():
        if dest.resolve() == source:
            return
    elif dest.exists():
        raise FileExistsError(f"Refusing to replace {dest}")
    with TemporaryDirectory(dir=folder) as stage:
        link = Path(stage) / name
        link.symlink_to(relpath(source, folder.resolve()))
        link.replace(dest)
    if not dest.samefile(source):
        raise OSError(f"Shortcut verification failed for {dest}")


def publish(term, name, source, root=ROOT):
    if source.suffix == '.xlsx':
        with ZipFile(source) as book:
            if book.testzip() or 'xl/workbook.xml' not in book.namelist():
                raise ValueError(f"Invalid workbook {source}")
    elif not source.read_bytes().strip():
        raise ValueError(f"Empty report {source}")
    shortcut(root / 'outputs' / term, name, source)


def rotate_runs(term, root=ROOT):
    reports = root / 'reports'
    history = reports / 'archive' / term / 'runs'
    manifests = generated_files(reports, f'syllabus-extraction-{term}', '.json')
    if not manifests:
        return
    # Keep unversioned baselines, referenced runs and the newest run and pair per intake.
    pinned = set()
    for path in reports.rglob('*'):
        if 'archive' in path.relative_to(reports).parts or not path.is_file():
            continue
        if path.suffix in {'.md', '.json'} and not path.name.startswith(('syllabus-extraction-', 'reconciliation-')):
            pinned.update(re.findall(r'(?:syllabus-extraction|reconciliation)-[\w-]+\.json', path.read_text()))
    runs = []
    for path in manifests:
        data = json.loads(path.read_bytes())
        if data['semester'] != term:
            raise ValueError(f"Semester mismatch in {path}")
        pair = path.with_name(path.name.replace('syllabus-extraction-', 'reconciliation-'))
        runs.append((data['timestamp'], data['intake'], path, pair))
    seen, complete = set(), set()
    for _, intake, path, pair in sorted(runs, reverse=True):
        keep = (intake not in seen or intake not in complete or '_' not in path.name
                or path.name in pinned or pair.name in pinned)
        seen.add(intake)
        if pair.is_file():
            complete.add(intake)
        if keep:
            continue
        for item in (pair, path):
            if item.is_file() and not item.is_symlink():
                archive_file(item, history / item.name)


def link_coverage(term, source, root=ROOT):
    folder = root/'outputs'/term
    publish(term, source.name, source, root)
    for link in folder.glob('*.md'):
        if link == folder/source.name or not link.is_symlink():
            continue
        target = link.resolve()
        if target.parent != source.parent.resolve():
            continue
        if (link.name == 'Coverage.md' and target.name.startswith(f'courses{term}reconciled')) or (
                link.name == target.name and link.name.startswith(f'coverage{term}_')):
            link.unlink()


def refresh(term, root=ROOT):
    canonical = root / f'cannonical{term}'
    for stem, label in [(f'offerings{term}processed', 'Course directory.xlsx'),
                        (f'data{term}reconciled', 'Reconciled courses.xlsx')]:
        files = generated_files(canonical, stem, Path(label).suffix)
        if len(files) == 1:
            publish(term, label, files[0], root)
        elif files:
            print(f"Multiple candidates for {label}. Keeping existing shortcut.")
    reports = generated_files(canonical, f'coverage{term}', '.md')
    if len(reports) == 1:
        link_coverage(term, reports[0], root)
    validation = root / 'reports' / 'validation' / term
    if validation.is_dir():
        shortcut(root / 'outputs' / term, 'Validation', validation)
    rotate_runs(term, root)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('term')
    parser.add_argument('--sample', type=Path)
    parser.add_argument('--pilot', type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r'(?:F|S|Su|W)\d{2}', args.term):
        parser.error('Use a semester code such as F26.')
    if args.sample:
        publish(args.term, 'Policy sample.xlsx', args.sample)
    if args.pilot:
        publish(args.term, 'Policy review.xlsx', args.pilot)
    if not (args.sample or args.pilot):
        refresh(args.term)
    print(ROOT / 'outputs' / args.term)
