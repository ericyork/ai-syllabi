"""Read and normalize the semester Course Offerings workbook."""

import json
from hashlib import sha256
from pathlib import Path
import re
from typing import NamedTuple

from xlsx_rows import workbook_rows
from corpus_store import read_snapshot, save_snapshot


UNIT_KEY = Path(__file__).with_name("owning-unit-abbreviations.json")
OFFERINGS_NAME = re.compile(r"course[\s_.-]*offern?ings.*\.xlsx$", re.I)
TERM_PREFIXES = {"Fall": "F", "Spring": "S", "Summer": "Su", "Winter": "W"}
EXPERIENTIAL_TAB = "Experiential"
INTAKE_TABS = ("Undergraduate", EXPERIENTIAL_TAB, "Labs", "Graduate")
FORMAT_TABS = {
    "experiential": EXPERIENTIAL_TAB,
    "internship": EXPERIENTIAL_TAB,
    "research": EXPERIENTIAL_TAB,
    "independent study": EXPERIENTIAL_TAB,
    "lab": "Labs",
    "laboratory": "Labs",
}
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


def course_directory_path(root, period):
    year = period[-2:]
    term = TERM_PREFIXES[period[:-2]] + year
    return root / f"cannonical{term}" / f"offerings{term}processed.xlsx"


def latest_course_directory(root, period):
    default = course_directory_path(root, period)
    candidates = [path for path in default.parent.glob(f"{default.stem}_*.xlsx") if path.is_file()]
    if default.is_file():
        candidates.append(default)
    return max(candidates, key=lambda path: (path.stat().st_mtime_ns, path.name), default=default)


def graduate_course(course):
    designation = course.rsplit(" ", 1)[-1]
    number = re.match(r"[0-9]+", designation)
    return bool(number and int(number[0]) >= 5000)


def lecture_format(instructional_format):
    return instructional_format.casefold() == "lecture"


def discussion_with_lecture(course, instructional_format, lecture_courses):
    return course in lecture_courses and instructional_format.casefold() == "discussion"


def section_tab(course, instructional_format, meeting_type, lecture_courses):
    if graduate_course(course):
        return "Graduate"
    if discussion_with_lecture(course, instructional_format, lecture_courses):
        return "Labs"
    default = EXPERIENTIAL_TAB if meeting_type.casefold() == "arranged" else "Undergraduate"
    return FORMAT_TABS.get(instructional_format.casefold(), default)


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


def offerings_snapshot(source):
    content = source.read_bytes()
    digest = sha256(content).hexdigest()
    parser = Path(__file__).read_bytes() + Path(__file__).with_name("xlsx_rows.py").read_bytes()
    key = sha256(parser + digest.encode()).hexdigest()
    saved = read_snapshot("roster", key)
    if saved is None:
        period, records, count = parse_offerings(content)
        saved = period, list(records), count
        save_snapshot("roster", key, saved)
    period, records, count = saved
    return digest, (period, tuple(Section(*row) for row in records), count)


def load_offerings(source):
    return offerings_snapshot(source)[1]


def parse_offerings(content):
    records = {}
    source_rows = 0
    for sheet_number, rows in enumerate(workbook_rows(content, collapse_whitespace=False), 1):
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
