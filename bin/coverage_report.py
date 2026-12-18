"""Create the LAS working group's course coverage report from a verified semester."""
from collections import defaultdict
from datetime import datetime
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from course_offerings import find_offerings, offerings_snapshot, owning_unit_codes
from organize_outputs import link_coverage
from output_archive import REPORT_ARCHIVE, archive_coverage_reports, archive_file, generated_files, publication_version

ROOT = Path(__file__).resolve().parents[1]


def latest(term):
    manifests = generated_files(ROOT/'reports', 'syllabus-extraction-'+term, '.json')
    _, path, manifest = max((datetime.fromisoformat(m['timestamp']), p, m)
                                for p in manifests for m in [json.loads(p.read_bytes())])
    pair = path.with_name(path.name.replace('syllabus-extraction-', 'reconciliation-'))
    if not pair.exists():
        raise ValueError(f'Finish reconciliation for {path.name} first.')
    result = json.loads(pair.read_bytes())
    digest, (period, rows, _) = offerings_snapshot(find_offerings(Path(manifest['intake'])))
    if not (digest == result['workday_sha256'] == manifest['course_offerings_sha256']
            and period == result['semester'] and term == manifest['semester']
            and Path(result['copy_status']['workbook']).is_file()):
        raise ValueError('Roster or published workbook changed. Update the semester first.')
    matched = {(r['course'], r['section']) for r in result['confirmed_workday_sections']}
    if len(matched) != result['copy_status']['yes'] or not matched <= {(r.course, r.section) for r in rows}:
        raise ValueError('Confirmed sections disagree with the roster or reconciliation.')
    return Path(manifest['output']), term, rows, result


# Reviewed intake exceptions only. Zero course coverage alone does not establish submission.
FOLDER_GAPS = {
    'Fall 2026': {
        'GDCB': 'The shared folder was empty.',
        'EEB': 'The shared folder contained only an EEOB syllabus and two spreadsheets.',
        'ECON': 'The folder contained copies of Statistics files.',
    },
}


def groups(rows, covered, semester):
    units, _ = owning_unit_codes(rows)
    courses = defaultdict(set)
    for row in rows:
        courses[row.unit].add(row.course)
    blocks = [[[], []], [[], []]]
    gaps, departments, programs, partial = [], [], [], []
    for unit in sorted(courses, key=lambda key: units[key].casefold()):
        codes = courses[unit]
        code = units[unit]
        name = unit.removeprefix(code+' - ').removesuffix(' Department').removesuffix(' - S')
        name = name.replace(' & ', ' and ').removeprefix('Roy J. Carver Department of ').replace(' And ', ' and ')
        name = name.replace('Womens ', 'Women’s ').replace('Latino/A', 'Latino/a')
        count, total = len(covered & codes), len(codes)
        missing = 100*count < 5*total
        if missing or code in {'BCB', 'BCBIO'}:
            name += f' ({code})'
        reason = FOLDER_GAPS.get(semester, {}).get(code)
        if count == 0 and reason:
            gaps.append((name, f'(0/{total})', reason))
            continue
        if missing:
            label = unit.removeprefix(code+' - ').removesuffix(' Department').removesuffix(' - S')
            label = label.replace(' And ', ' and ').replace('Womens ', 'Women’s ')
            group = departments if unit.endswith(' Department') else programs
            group.append(f'**{code}** ({label})')
            if count:
                partial.append(f"{code} ({count:,} of {total:,}, {count / total:.1%})")
        blocks[not unit.endswith(' Department')][missing].append((name, f'({count}/{total})'))
    for block in blocks:
        for column in block:
            column.sort(key=lambda item: item[0].casefold())
    return blocks, sorted(gaps), departments, programs, partial


def snapshot(result, covered, total, departments, programs, partial):
    threshold = ("“Not reporting” means fewer than 5% of the unit’s distinct Workday courses have coverage "
                 "across undergraduate and graduate levels combined.")
    if partial:
        threshold += f" Units with partial coverage include {', '.join(partial)}."

    def ratio(numerator, denominator):
        return f"{numerator:,} of {denominator:,} ({numerator / denominator:.1%})" if denominator else "0 of 0"

    roster_sections = result["copy_status"]["yes"] + result["copy_status"]["no"]
    directed = sum(all(source.get("coverage_by_user_direction") and not source.get("coverage_from_lecture")
                       for source in item["syllabi"])
                   for item in result["confirmed_workday_sections"])
    discussions = sum(all(source.get("coverage_from_lecture") for source in item["syllabi"])
                      for item in result["confirmed_workday_sections"])
    lines = ["## Snapshot", "",
             f"- **{result['eligible_syllabi']:,} distinct syllabi** with verified Markdown and JSON copies.",
             f"- **Section coverage: {ratio(result['copy_status']['yes'], roster_sections)}.** "
             "Each Workday course and section combination counts once.",
             f"- **Course coverage: {ratio(len(covered), total)}.** "
             "Each Workday course code counts once when at least one of its sections is covered.",
             f"- **Departments not reporting:** {', '.join(departments) or 'None'}",
             f"- **Programs not reporting:** {', '.join(programs) or 'None'}",
             "", threshold, ""]
    if directed:
        lines.insert(5, f"- **{directed:,} covered sections** count under the user-approved rule for plausible Workday "
                        "sections when a syllabus leaves its section scope unspecified.")
    if discussions:
        lines.insert(5 + bool(directed), f"- **{discussions:,} undergraduate discussion sections** count as covered by a "
                                        "verified lecture syllabus for the same course.")
    if cancelled := result.get("cancelled_sections"):
        lines.insert(lines.index("", 4), f"- **{len(cancelled):,} cancelled sections with copied syllabi** are on the "
                     "**Cancelled** tab. These rows are outside the Workday coverage figures.")
    if extra := result.get("outside_las_sections"):
        documents = {source["sha256"] for row in extra for source in row["syllabi"]}
        lines.insert(lines.index("", 4), f"- **OutsideLAS** lists {len(extra)} course rows from "
                     f"{len(documents)} documents outside the LAS roster. "
                     "They are excluded from course and section coverage.")
    return lines


def markdown(rows, result, stamp):
    period = result['semester']
    semester = f'{period[:-2]} 20{period[-2:]}'
    covered = {row['course'] for row in result['confirmed_workday_sections']}
    total = len({row.course for row in rows})
    lines = [f'# LAS syllabus coverage — {semester}', '',
             f'{len(covered):,} of {total:,} courses ({len(covered)/total:.1%}) '
             'have a syllabus on file for at least one section.', '']
    blocks, gaps, departments, programs, partial = groups(rows, covered, semester)
    for title, columns in zip(['Departments', 'Programs'], blocks):
        for status, items in zip(['Reported', 'Not reporting'], columns):
            lines.extend([f'## {title} — {status}', ''])
            lines.extend(f'{i}. {name} {ratio}' for i, (name, ratio) in enumerate(items, 1))
            lines.append('')
    lines.extend(['Each fraction shows how many of the unit’s undergraduate and graduate courses '
                  'have a syllabus on file. “Not reporting” means fewer than 5% of the unit’s '
                  'courses have a syllabus on file. Units with confirmed folder issues are listed separately.', ''])
    if gaps:
        lines.extend(['## Reported-No Syllabi Found', ''])
        lines.extend(f'{i}. {name} {ratio} — {reason}'
                     for i, (name, ratio, reason) in enumerate(gaps, 1))
        lines.append('')
    lines.extend(snapshot(result, covered, total, departments, programs, partial))
    lines.extend(['---', '', f'Updated: {stamp}', ''])
    return '\n'.join(lines)


def publish_coverage(root, term, rows, result, stamp, *, historical=False):
    content = markdown(rows, result, stamp).encode('utf-8')
    archive = root / REPORT_ARCHIVE
    folder = archive if historical else root
    folder.mkdir(parents=True, exist_ok=True)
    stem = 'coverage'+term
    target = folder/f'{stem}_{stamp}.md'
    if target.exists() or target.is_symlink():
        if target.is_symlink() or target.read_bytes() != content:
            raise FileExistsError(f'Preserved existing report {target}')
    else:
        if (archive/target.name).exists():
            raise FileExistsError(f'Archived report already exists for {stamp}')
        with TemporaryDirectory(dir=folder) as tmp:
            draft = Path(tmp)/target.name
            draft.write_bytes(content)
            target.hardlink_to(draft)
    if target.read_bytes() != content:
        raise OSError(f'Coverage report verification failed for {target}')
    if not historical:
        link_coverage(term, target, root.parent)
        archive_coverage_reports(target, term, root.parent/'reports')
        for old in generated_files(root, stem, '.md'):
            if old != target:
                archive_file(old, archive/old.name)
    return target


def main(term):
    if not re.fullmatch(r'(F|S|Su|W)\d{2}', term):
        raise ValueError('Expected a semester code such as F26.')
    print(publish_coverage(*latest(term), publication_version()))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv)>1 else 'F26')
