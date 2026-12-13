"""Task 1: Build the course-section directory for a semester."""

import argparse
from functools import cache
import json
from pathlib import Path
import re
from string import ascii_uppercase
from tempfile import NamedTemporaryFile
from textwrap import wrap
from typing import NamedTuple
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import xlsxwriter
from xlsxwriter.exceptions import XlsxWriterException

from xlsx_rows import workbook_rows


ROOT = Path(__file__).resolve().parents[1]
UNIT_KEY = ROOT / "bin" / "owning-unit-abbreviations.json"
OFFERINGS_NAME = re.compile(r"course[\s_.-]*offern?ings.*\.xlsx$", re.I)
EXPERIENTIAL_TAB = "Experiential and Internship"
FORMAT_TABS = {
    "experiential": EXPERIENTIAL_TAB,
    "internship": EXPERIENTIAL_TAB,
    "independent study": "Independent Study",
    "lab": "Labs",
    "laboratory": "Labs",
}
TAB_NAMES = ("Undergraduate", EXPERIENTIAL_TAB, "Independent Study", "Labs", "Graduate")
UNIT_BORDER = "#404040"
COURSE_BORDER = "#A9B6C1"
COLUMNS = (
    ("Owning Unit", 118), ("Course", 103), ("Section", 75),
    ("Section Title", 306), ("Instructor", 180), ("Format", 131),
    ("Delivery", 110), ("Meeting Type", 124), ("Meeting Pattern", 201),
    ("Semester", 106), ("Enrolled", 88),
)
SOURCE_HEADERS = (
    ("owning academic unit",), ("course",), ("course section",),
    ("instructor - role 1", "instructor name", "instructor"), ("instructional format",),
    ("delivery mode",), ("meeting type",), ("meeting patterns", "meeting pattern"),
    ("academic period",), ("number of enrollments",), ("academic level",),
)


class Section(NamedTuple):
    unit: str
    course: str
    section: str
    title: str
    instructor: str
    format: str
    delivery: str
    meeting_type: str
    meeting_pattern: str
    period: str
    enrollments: int | str
    level: str


def find_offerings(path):
    if not path.exists():
        fall_aliases = {"intake-26F": "intake-26Fall", "intake-26Fall": "intake-26F"}
        alias = fall_aliases.get(path.name)
        if alias and path.with_name(alias).is_dir():
            path = path.with_name(alias)
        else:
            raise ValueError(f"Semester Course Offerings workbook not found at {path}.")
    if path.is_file() and path.suffix.lower() == ".xlsx":
        return path
    if not path.is_dir():
        raise ValueError(f"Expected a semester intake directory or an XLSX workbook at {path}.")
    candidates = sorted(p for p in path.iterdir() if p.is_file()
                        and not p.name.startswith((".", "~$")) and OFFERINGS_NAME.search(p.name))
    if not candidates:
        raise ValueError(f"Semester Course Offerings workbook not found in {path}.")
    if len(candidates) > 1:
        raise ValueError(f"Multiple Course Offerings workbooks in {path}. Pass the exact workbook path.")
    return candidates[0]


def period_code(period):
    # Drop the date range and support both "2026 Fall Semester" and "Fall 2026".
    label = " ".join(period.split("(", 1)[0].lower().split())
    label = re.sub(r"\b(?:semester|term|session)\b", "", label).strip()
    parts = label.split()
    if len(parts) == 2:
        if parts[0].isdigit():
            parts.reverse()
        season, year = parts
        if season in {"fall", "spring", "summer", "winter"} and re.fullmatch(r"[0-9]{4}", year):
            return f"{season.title()}{year[-2:]}"
    raise ValueError(f"Unrecognized academic period {period!r}.")


def parse_section(values):
    (unit, course_text, section_text, instructor, instructional_format, delivery,
     meeting_type, meeting_pattern, period, enrollment_text, level) = values
    course = " ".join(course_text.split(" - ", 1)[0].upper().split())
    identifier, _, title = section_text.partition(" - ")
    identifier = " ".join(identifier.upper().split())
    section = identifier.removeprefix(course + "-")
    if (not course or section == identifier or not re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*", section)
            or not all((unit, instructional_format, delivery, meeting_type))):
        raise ValueError("Missing or inconsistent course, section, unit, instructional format, delivery, or meeting type.")
    if level.casefold() not in {"undergraduate", "graduate"}:
        raise ValueError(f"Unrecognized academic level {level!r}.")
    if enrollment_text and not re.fullmatch(r"[0-9]+", enrollment_text):
        raise ValueError(f"Expected a whole enrollment count, found {enrollment_text!r}.")
    enrollments = int(enrollment_text) if enrollment_text else ""
    return Section(unit, course, section, title, instructor, instructional_format, delivery,
                   meeting_type, meeting_pattern, period_code(period), enrollments, level.casefold())


def merge_section(previous, section):
    merged = {}
    for field in section._fields:
        old, new = getattr(previous, field), getattr(section, field)
        if new == "" or old == new:
            continue
        if old == "":
            merged[field] = new
        elif field in {"instructor", "meeting_pattern"}:
            merged[field] = "\n".join(dict.fromkeys([*old.splitlines(), *new.splitlines()]))
        else:
            raise ValueError(f"Conflicting {field.replace('_', ' ')} for {section.course}-{section.section}.")
    return previous._replace(**merged)


def load_offerings(source):
    records = {}
    source_rows = 0
    for sheet_number, rows in enumerate(workbook_rows(source.read_bytes(), collapse_whitespace=False), 1):
        columns = None
        for row_number, row in enumerate(rows, 1):
            if columns is None:
                headers = {" ".join(value.casefold().split()): column for column, value in row.items()}
                found = [next((headers[name] for name in names if name in headers), None)
                         for names in SOURCE_HEADERS]
                if all(found):
                    columns = found
                continue

            values = [row.get(column, "") for column in columns]
            if not (values[1] or values[2]):
                continue
            try:
                section = parse_section(values)
                key = (section.period, section.course, section.section)
                records[key] = merge_section(records[key], section) if key in records else section
            except ValueError as error:
                raise ValueError(f"Worksheet {sheet_number}, row {row_number}: {error}") from error
            source_rows += 1
    if not records:
        raise ValueError("No course sections found under the expected Course Offerings headers.")
    periods = {section.period for section in records.values()}
    if len(periods) != 1:
        raise ValueError("The Semester Course Offerings workbook must cover one academic period.")
    return periods.pop(), records.values(), source_rows


def section_order(record):
    # Keep section IDs as text in Excel and sort natural numeric runs in the saved directory.
    section = re.sub(r"[0-9]+", lambda match: match[0].zfill(8), record.section)
    return record.unit.casefold(), record.course, section, record.section


def owning_unit_codes(records):
    known = json.loads(UNIT_KEY.read_text(encoding="utf-8"))
    subjects_by_unit = {}
    for section in records:
        if section.unit not in known:
            subjects = subjects_by_unit.setdefault(section.unit, set())
            subjects.add(section.course.rsplit(maxsplit=1)[0])

    guesses = {}
    for unit, subjects in sorted(subjects_by_unit.items()):
        prefix = unit.partition(" - ")[0]
        if prefix != unit and re.fullmatch(r"[A-Z][A-Z&/0-9 ]{0,11}", prefix):
            guesses[unit] = prefix
        elif len(subjects) == 1:
            guesses[unit] = next(iter(subjects))
        else:
            words = re.findall(r"[A-Za-z0-9]+", unit.upper())
            ignored = {"AND", "DEPARTMENT", "FOR", "OF", "PROGRAM", "S", "SCHOOL", "THE"}
            guesses[unit] = "".join(word[0] for word in words if word not in ignored) or sorted(subjects)[0]
    return known | guesses, guesses


def display_section(section, units):
    times = [line.strip() for line in section.meeting_pattern.splitlines() if line.strip()]
    return section._replace(
        unit=units[section.unit],
        meeting_type="Standard" if section.meeting_type.casefold() == "standard meeting pattern" else section.meeting_type,
        meeting_pattern=" · ".join(times),
    )


def group_sections(records):
    sheets = {name: [] for name in TAB_NAMES}
    for section in sorted(records, key=section_order):
        if section.level == "graduate":
            name = "Graduate"
        else:
            default = EXPERIENTIAL_TAB if section.meeting_type.casefold() == "arranged" else "Undergraduate"
            name = FORMAT_TABS.get(section.format.casefold(), default)
        sheets[name].append(section)
    return sheets


def horizontal_border(section, adjacent):
    if adjacent is None or section.unit != adjacent.unit:
        return UNIT_BORDER
    if section.course != adjacent.course:
        return COURSE_BORDER
    return None


def add_sheet(workbook, name, sections):
    sheet = workbook.add_worksheet(name)
    header_font = {"font_name": "Inter", "font_size": 12, "bg_color": "#808080"}
    header = workbook.add_format({
        **header_font, "font_color": "white", "bold": True,
        "text_wrap": True, "valign": "vcenter",
    })
    body_font = {"font_name": "Calibri", "font_size": 12}
    body = workbook.add_format(body_font)

    @cache
    def cell_style(stripe, top, bottom, left, right):
        options = {
            **body_font, "bg_color": ("#FFFFFF", "#F2F2F2")[stripe],
            "valign": "top", "text_wrap": True,
        }
        for side, color in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
            if color:
                options[side] = 1
                options[f"{side}_color"] = color
        return workbook.add_format(options)

    last_column = len(COLUMNS) - 1
    sheet.write_row(0, 0, [label for label, _ in COLUMNS], header)
    sheet.set_row(0, 34, workbook.add_format(header_font))
    sheet.set_default_row(16)
    sheet.freeze_panes(1, 3)
    sheet.autofilter(0, 0, len(sections), last_column)
    for column, (_, width) in enumerate(COLUMNS):
        sheet.set_column_pixels(column, column, width, body)

    stripe = 1
    for index, section in enumerate(sections):
        row_number = index + 1
        previous = sections[index - 1] if index else None
        following = sections[row_number] if row_number < len(sections) else None
        top = horizontal_border(section, previous)
        bottom = horizontal_border(section, following)
        if top:
            stripe = 1 - stripe

        values = section[:-1]
        for column, value in enumerate(values):
            left = UNIT_BORDER if column == 0 else COURSE_BORDER
            right = UNIT_BORDER if column == last_column else COURSE_BORDER
            if sheet.write(row_number, column, value, cell_style(stripe, top, bottom, left, right)):
                raise ValueError(f"{name} row {row_number + 1} exceeds Excel's cell limits.")
        lines = max(
            sum(max(1, len(wrap(line, width // 7 - 4))) for line in str(value).split("\n"))
            for value, (_, width) in zip(values, COLUMNS)
        )
        sheet.set_row(row_number, min(405, lines * 15 + 5))


def save_directory(output, sheets):
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=output.parent, suffix=".xlsx", delete=False) as handle:
        temporary = Path(handle.name)
    try:
        with xlsxwriter.Workbook(temporary, {"strings_to_formulas": False, "strings_to_urls": False}) as workbook:
            for name, sections in sheets.items():
                add_sheet(workbook, name, sections)
        actual_sheets = workbook_rows(temporary.read_bytes(), collapse_whitespace=False)
        headers = tuple(label for label, _ in COLUMNS)
        columns = ascii_uppercase[:len(headers)]
        for actual, sections in zip(actual_sheets, sheets.values(), strict=True):
            expected = [headers, *(tuple(map(str, section[:-1])) for section in sections)]
            read_back = [tuple(row.get(column, "") for column in columns) for row in actual]
            if read_back != expected:
                raise ValueError("The saved directory failed workbook read-back verification.")
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Semester intake folder or exact Course Offerings XLSX path")
    parser.add_argument("--output", type=Path, help="Override the default reports/course-directory-SemYY.xlsx")
    args = parser.parse_args()
    try:
        source = find_offerings(args.input)
        period, records, source_rows = load_offerings(source)
        output = args.output or ROOT / "reports" / f"course-directory-{period}.xlsx"
        if output.suffix.lower() != ".xlsx" or output.resolve() == source.resolve():
            raise ValueError("Output must be an XLSX path separate from the source workbook.")
        units, guesses = owning_unit_codes(records)
        sheets = group_sections(display_section(section, units) for section in records)
        save_directory(output, sheets)
    except (OSError, ValueError, IndexError, KeyError, ParseError, BadZipFile, XlsxWriterException) as error:
        parser.exit(1, f"Task 1: {error}\n")

    print(f"Source: {source}")
    print(f"Read {source_rows:,} rows and found {len(records):,} unique course sections.")
    print(f"Saved and verified: {output}")
    for name, sections in sheets.items():
        print(f"  {name}: {len(sections):,} sections")
    if guesses:
        print("Owning unit abbreviations to confirm:")
        for unit, abbreviation in guesses.items():
            print(f"  {unit}: {abbreviation}")


if __name__ == "__main__":
    main()
