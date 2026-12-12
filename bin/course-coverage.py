"""Match saved syllabus extractions to the semester course offerings workbook."""

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import posixpath
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

SHEET = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
COURSE = re.compile(r"^([A-Z][A-Z&]+)\s+(\d{3,4}[A-Z]{0,2})\b", re.IGNORECASE)
DESIGNATOR = re.compile(
    r"^course\s+(?:designator|designation|code|number|id|prefix\s+and\s+number|section)"
    r"(?:\s*[:–—-]\s*|\s+(?=[A-Z]+\s*\d)|$)", re.IGNORECASE)
BODY_HEADING = re.compile(r"^(?:course description|learning outcomes|prerequisites)\s*:?", re.IGNORECASE)
NON_IDENTITY = re.compile(r"\b(?:prerequisites?|co-requisites?|prior completion)\b", re.IGNORECASE)


def text_content(node):
    return "".join(t.text or "" for t in node.iter(SHEET + "t"))


def workbook_rows(content):
    with zipfile.ZipFile(BytesIO(content)) as archive:
        shared = []
        if "xl/sharedStrings.xml" in archive.namelist():
            shared = [text_content(item) for item in ET.fromstring(archive.read("xl/sharedStrings.xml"))]
        relationships = {
            child.get("Id"): child.get("Target")
            for child in ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
            if child.get("Type", "").endswith("/worksheet") and child.get("TargetMode") != "External"
        }
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        for sheet in workbook.iter(SHEET + "sheet"):
            target = relationships.get(sheet.get(REL_ID))
            if not target:
                continue
            part = target.lstrip("/") if target.startswith("/") else posixpath.normpath("xl/" + target)
            rows = []
            for row in ET.fromstring(archive.read(part)).iter(SHEET + "row"):
                values = {}
                for cell in row.findall(SHEET + "c"):
                    reference = re.match(r"[A-Z]+", cell.get("r", ""))
                    if not reference:
                        continue
                    value = cell.findtext(SHEET + "v") or ""
                    kind = cell.get("t")
                    if kind == "s" and value:
                        value = shared[int(value)]
                    elif kind == "inlineStr":
                        value = text_content(cell)
                    values[reference[0]] = " ".join(value.split())
                rows.append(values)
            yield rows


def load_roster(content):
    courses = {}
    terms = set()
    row_count = 0
    for rows in workbook_rows(content):
        columns = None
        for row in rows:
            if columns is None:
                headers = {name.casefold(): column for column, name in row.items()}
                if {"course", "academic period", "owning academic unit"} <= headers.keys():
                    columns = [headers[key] for key in ("course", "academic period", "owning academic unit")]
                continue
            course, term, department = (row.get(column, "") for column in columns)
            if not course:
                continue
            match = COURSE.match(course)
            if not match or not term or not department:
                raise ValueError("A roster row is missing a recognized course code, academic period, or owning unit.")
            code = " ".join(match.groups()).upper()
            courses.setdefault(code, set()).add(department)
            terms.add(term)
            row_count += 1
    if not courses:
        raise ValueError("No course roster found. Expected Course, Academic Period, and Owning Academic Unit columns.")
    if len(terms) != 1:
        raise ValueError("The roster must contain one academic period.")
    return courses, terms.pop(), row_count


def syllabus_lines(blocks):
    for block in blocks:
        if block.get("part", "word/document.xml") != "word/document.xml":
            continue
        if block.get("page", 1) != 1:
            break
        for line in block["text"].splitlines():
            if line.strip():
                yield line.strip(), {key: block[key] for key in ("page", "part", "paragraph") if key in block}


def identify_course(result, roster, pattern):
    with Path(result["output"]).open(encoding="utf-8") as stream:
        blocks = json.load(stream)["extraction"]["blocks"]

    def codes(text):
        return sorted({" ".join(found.groups()).upper() for found in pattern.finditer(text)})

    def decision(candidates, method, text, locator=None):
        matches = [code for code in candidates if code in roster]
        return {"status": "matched" if matches else "not_in_roster",
                "codes": matches, "candidates": candidates, "method": method,
                "text": text, "locator": locator}

    lines = []
    for line in syllabus_lines(blocks):
        lines.append(line)
        if len(lines) == 36:
            break
    filename = Path(result["path"]).stem
    file_codes = codes(filename)
    for index, (line, locator) in enumerate(lines):
        label = DESIGNATOR.match(line)
        if not label:
            continue
        value = line[label.end():].strip()
        if not value and index + 1 < len(lines):
            value, locator = lines[index + 1]
        candidates = codes(value) if len(value) <= 180 else []
        if candidates:
            return decision(candidates, "explicit_course_label", value, locator)

    for line, locator in lines[:16]:
        if BODY_HEADING.match(line):
            break
        first = pattern.search(line)
        if not first or len(line) > 180:
            continue
        prefix = line[:first.start()].strip(" :–—-")
        if prefix and not re.search(r"\bsyllabus\b", line, re.IGNORECASE):
            continue
        candidates = codes(NON_IDENTITY.split(line, maxsplit=1)[0])
        if not candidates:
            continue
        if file_codes and set(candidates).isdisjoint(file_codes):
            return {"status": "ambiguous", "codes": [], "candidates": sorted(set(candidates + file_codes)),
                    "method": "conflicting_header_and_filename", "text": line, "locator": locator}
        return decision(candidates, "leading_header", line, locator)
    if len(file_codes) == 1:
        return decision(file_codes, "filename", filename)
    if file_codes:
        return {"status": "ambiguous", "codes": [], "candidates": file_codes, "method": "filename", "text": filename}
    return {"status": "unidentified", "codes": []}


def coverage(path, results):
    content = path.read_bytes()
    courses, term, row_count = load_roster(content)
    subjects = sorted({code.split()[0] for code in courses}, key=lambda value: (-len(value), value))
    pattern = re.compile(r"(?<![A-Z0-9])(" + "|".join(map(re.escape, subjects)) +
                         r")[ \t_.-]*(\d{3,4}[A-Z]{0,2})(?![A-Z0-9])", re.IGNORECASE)
    decisions = []
    matched = set()
    for result in results:
        evidence = identify_course(result, courses, pattern)
        matched.update(evidence["codes"])
        decisions.append({"path": result["path"], "archive": result.get("archive"), **evidence})
    departments = {}
    for code, units in courses.items():
        for unit in units:
            departments.setdefault(unit, set()).add(code)
    key = Path(__file__).with_name("owning-unit-abbreviations.json")
    abbreviations = json.loads(key.read_text(encoding="utf-8"))
    department_coverage = [
        {"name": unit, "abbreviation": abbreviations.get(unit),
         "coveredCourses": len(codes & matched), "totalCourses": len(codes)}
        for unit, codes in departments.items()
    ]
    department_coverage.sort(key=lambda unit: (not unit["abbreviation"],
                                                (unit["abbreviation"] or unit["name"]).casefold()))
    covered_units = [unit["name"] for unit in department_coverage if unit["coveredCourses"]]
    digest = hashlib.sha256(content).hexdigest()
    return {
        "status": "available", "roster": str(path), "rosterSha256": digest, "term": term,
        "rosterRows": row_count, "totalCourses": len(courses), "coveredCourses": len(matched),
        "percent": round(100 * len(matched) / len(courses), 1), "matchedCourseCodes": sorted(matched),
        "totalDepartments": len(departments), "coveredDepartments": covered_units,
        "departmentCoverage": department_coverage,
        "uncoveredDepartments": [{"name": unit, "totalCourses": len(departments[unit])}
                                 for unit in sorted(set(departments) - set(covered_units))],
        "matchedFiles": sum(bool(item["codes"]) for item in decisions),
        "unmatchedFiles": sum(not item["codes"] for item in decisions),
        "matches": decisions,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    args = parser.parse_args()
    try:
        result = coverage(args.workbook, json.load(sys.stdin))
    except (OSError, ValueError, IndexError, KeyError, ET.ParseError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Coverage unavailable: {error}\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
