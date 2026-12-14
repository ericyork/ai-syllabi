"""Task 1 Intake: Build the course-section directory for a semester."""

import argparse
from functools import cache
import json
from pathlib import Path
import re
from string import ascii_uppercase
from tempfile import NamedTemporaryFile
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import xlsxwriter
from xlsxwriter.exceptions import XlsxWriterException

from course_offerings import course_directory_path, display_section, find_offerings, offerings_snapshot, owning_unit_codes
from xlsx_rows import workbook_rows


ROOT = Path(__file__).resolve().parents[1]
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
WINDOW_SIZE = (2400, 1500)
COLUMNS = (
    ("Unit", 68), ("Course", 103), ("Section", 75),
    ("Section Title", 433), ("Instructor", 221), ("Format", 131),
    ("Delivery", 110), ("Meeting Type", 124), ("Meeting Pattern", 201),
    ("Semester", 106), ("Enrolled", 88),
)


def section_order(record):
    # Keep section IDs as text in Excel and sort natural numeric runs in the saved directory.
    section = re.sub(r"[0-9]+", lambda match: match[0].zfill(8), record.section)
    return record.unit.casefold(), record.course, section, record.section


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
    def cell_style(stripe, top, bottom, left, right, bold):
        options = {
            **body_font, "bg_color": ("#FFFFFF", "#F2F2F2")[stripe],
            "valign": "top", "text_wrap": True, "bold": bold,
        }
        for side, color in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
            if color:
                options[side] = 1
                options[f"{side}_color"] = color
        return workbook.add_format(options)

    first_column = 1
    last_column = len(COLUMNS)
    sheet.write_row(0, first_column, [label for label, _ in COLUMNS], header)
    sheet.write(0, last_column, COLUMNS[-1][0], workbook.add_format({
        **header_font, "font_color": "white", "bold": True, "text_wrap": True,
        "valign": "vcenter", "right": 1, "right_color": "#000000",
    }))
    sheet.set_row(0, 34)
    sheet.set_default_row(20)
    sheet.freeze_panes(1, 4)
    sheet.set_column_pixels(0, 0, 11)
    for column, (_, width) in enumerate(COLUMNS, first_column):
        sheet.set_column_pixels(column, column, width, body)

    stripe = 1
    row_number = 1
    for index, section in enumerate(sections):
        previous = sections[index - 1] if index else None
        following = sections[index + 1] if index + 1 < len(sections) else None
        top = horizontal_border(section, previous)
        bottom = horizontal_border(section, following)
        if top:
            stripe = 1 - stripe
        if top == UNIT_BORDER:
            sheet.set_row(row_number, 10, body)
            row_number += 1

        values = section[:-1]
        for column, value in enumerate(values, first_column):
            left = UNIT_BORDER if column == first_column else None
            right = "#000000" if column == last_column else None
            if sheet.write(row_number, column, value, cell_style(stripe, top, bottom, left, right, column == 2)):
                raise ValueError(f"{name} row {row_number + 1} exceeds Excel's cell limits.")
        row_number += 1
    sheet.autofilter(0, first_column, row_number - 1, last_column)


def save_directory(output, sheets):
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=output.parent, suffix=".xlsx", delete=False) as handle:
        temporary = Path(handle.name)
    try:
        with xlsxwriter.Workbook(temporary, {"strings_to_formulas": False, "strings_to_urls": False}) as workbook:
            workbook.set_size(*WINDOW_SIZE)
            for name, sections in sheets.items():
                add_sheet(workbook, name, sections)
        actual_sheets = workbook_rows(temporary.read_bytes(), collapse_whitespace=False)
        headers = tuple(label for label, _ in COLUMNS)
        columns = ascii_uppercase[1:1 + len(headers)]
        for actual, sections in zip(actual_sheets, sheets.values(), strict=True):
            expected = [headers, *(tuple(map(str, section[:-1])) for section in sections)]
            read_back = [tuple(row.get(column, "") for column in columns) for row in actual if row.get("C")]
            if read_back != expected:
                raise ValueError("The saved directory failed workbook read-back verification.")
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Semester intake folder or exact Course Offerings XLSX path")
    parser.add_argument("--output", type=Path, help="Override the course directory path under cannonical<term>/")
    parser.add_argument("--snapshot-info", action="store_true", help="Print roster and directory paths without writing a workbook.")
    args = parser.parse_args()
    try:
        source = find_offerings(args.input)
        digest, (period, records, source_rows) = offerings_snapshot(source)
        default_output = course_directory_path(ROOT, period)
        if args.snapshot_info:
            print(json.dumps({"source": str(source.resolve()), "sha256": digest,
                              "directory": str(default_output), "term": default_output.parent.name.removeprefix("cannonical")}))
            return
        output = args.output or default_output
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
