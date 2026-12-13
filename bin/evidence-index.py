"""Export a saved policy search to a filterable local Excel evidence index."""

import argparse
from collections import defaultdict
from contextlib import suppress
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from textwrap import wrap

import xlsxwriter

from policy_context import course_context, review_reason
from policy_heading import HEADING


ROOT = Path(__file__).resolve().parents[1]
LEVEL_ORDER = {"undergraduate": 0, "graduate": 1, "unclassified": 2}
STATUS_LABELS = {
    "candidates_found": "Passages captured",
    "no_candidate_found": "No passages detected",
    "source_incomplete": "Extraction gap",
}
PASSAGE_LABELS = {
    "explicit_ai_mention": "AI mention",
    "under_ai_heading": "Under AI heading",
    "external_ai_reference": "External reference",
    "potential_indirect_rule": "Possible indirect reference",
    "ai_policy_list_item": "AI policy list item",
}
COURSE_MATCH_LABELS = {
    "matched": "Roster matched",
    "not_in_roster": "Course found in source; no roster match",
    "ambiguous": "Conflicting or ambiguous source clues",
    "unidentified": "Course unidentified",
}
COURSE_METHOD_LABELS = {
    "explicit_course_label": "Course label in document",
    "leading_header": "Heading in document",
    "filename": "Filename",
    "conflicting_header_and_filename": "Document heading and filename disagree",
}
LINK_STATUS = {
    "not_fetched": "Text not retrieved",
    "destination_unresolved": "Destination unresolved",
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def source_location(location):
    if "page" in location:
        page = f"PDF page {location['page']}"
        if "lines" in location:
            start, end = location["lines"]
            page += f", line {start}" if start == end else f", lines {start}–{end}"
        return page
    if "paragraph" in location:
        part = location.get("part", "")
        label = "Word" if part in {"", "word/document.xml"} else part
        return f"{label} paragraph {location['paragraph']}"
    return f"Block {location['block']}"


def links_text(links):
    return "\n".join(
        " · ".join(filter(None, [link.get("label"), link.get("url"),
                                LINK_STATUS.get(link.get("status"), link.get("status"))]))
        for link in links
    )


def build_rows(search, intake, ocr_files, include_ambiguous):
    matches = defaultdict(set)
    evidence_by_source = {}
    subjects = {"M", "MUS", "IE"}
    for match in (intake.get("coverage") or {}).get("matches", []):
        matches[match["sha256"]].update(match["codes"])
        key = (match["sha256"], match["path"], match.get("archive"))
        evidence_by_source[key] = match
        subjects.update(code.split()[0] for code in match.get("candidates", []))
    subject_pattern = "|".join(re.escape(subject) for subject in sorted(subjects, key=lambda subject: (-len(subject), subject)))
    filename_pattern = re.compile(
        rf"(?<![A-Z0-9])(?:{subject_pattern})[ ._-]*\d{{4}}[A-Z]{{0,2}}"
        rf"(?:[-_]\d{{4}}[A-Z]{{0,2}})*(?![A-Z0-9])", re.I,
    )
    passages, syllabi, context_rows, review_rows = [], [], [], []
    for row in search["results"]:
        digest = row["sha256"]
        source = row["source"]["path"]
        archive = row["source"].get("archive")
        evidence = evidence_by_source.get((digest, source, archive), {})
        roster_codes = ", ".join(sorted(matches[digest]))
        candidates = ", ".join(evidence.get("candidates", []))
        method = evidence.get("method")
        from_document = candidates if method in {"explicit_course_label", "leading_header"} else ""
        filename_clues = ", ".join(
            dict.fromkeys(match.group() for match in filename_pattern.finditer(Path(source).stem))
        )
        course = roster_codes or from_document
        if not course and evidence.get("status") != "ambiguous":
            course = candidates or filename_clues
        course = course or "Unidentified"
        match_status = COURSE_MATCH_LABELS.get(evidence.get("status"), "No saved course decision")
        if not roster_codes and method == "filename":
            match_status = "Filename only; no roster match"
        elif not roster_codes and not candidates and filename_clues and evidence.get("status") != "ambiguous":
            match_status = "Filename clue; course unverified"
        level = row["academicLevel"].capitalize()
        gaps = "\n".join(flag.replace("_", " ") for flag in row["gaps"])
        locator = evidence.get("locator")
        policy_passages = [
            (number, candidate) for number, candidate in enumerate(row["candidates"], 1)
            if candidate["links"] or not HEADING.fullmatch(" ".join(candidate["text"].split()))
        ]
        context_count = review_count = passage_count = 0
        for number, candidate in policy_passages:
            context_reason = course_context(candidate)
            ambiguity = ""
            if not context_reason and not include_ambiguous:
                ambiguity = review_reason(candidate)
            context = candidate.get("listIntro") or candidate.get("precedingHeading") or {}
            passage_row = [
                course, candidate["text"], context.get("text", ""), source, roster_codes, level,
                source_location(candidate["location"]), links_text(candidate["links"]),
                source_location(context["location"]) if context else "",
                PASSAGE_LABELS.get(candidate["kind"], candidate["kind"]),
                archive or "", f"{digest}:{number}", match_status, from_document, filename_clues,
            ]
            if context_reason:
                context_rows.append([*passage_row, context_reason])
                context_count += 1
            elif ambiguity:
                review_rows.append([*passage_row, ambiguity])
                review_count += 1
            else:
                passages.append(passage_row)
                passage_count += 1
        search_status = row["status"]
        if not passage_count and search_status == "candidates_found":
            if row["gaps"]:
                search_status = "source_incomplete"
            elif review_count:
                search_status = "Needs review"
            else:
                search_status = "Course context only" if context_count else "Heading only"
        syllabi.append([
            course, level, STATUS_LABELS.get(search_status, search_status),
            passage_count, gaps, ocr_files.get(source, "") if not archive else "",
            evidence.get("text") or "", source, archive or "", digest, match_status,
            from_document, filename_clues, roster_codes, COURSE_METHOD_LABELS.get(method, ""),
            source_location(locator) if locator else "", context_count, review_count,
        ])
    for rows, level_column, path_column in (
        (passages, 5, 3), (context_rows, 5, 3), (review_rows, 5, 3), (syllabi, 1, 7),
    ):
        rows.sort(key=lambda row: (
            LEVEL_ORDER.get(row[level_column].lower(), len(LEVEL_ORDER)), row[0] == "Unidentified",
            row[0].casefold(), row[path_column].casefold(),
        ))
    short_levels = {"Undergraduate": "UG", "Graduate": "G"}
    for row in (*passages, *context_rows, *review_rows):
        row[5] = short_levels.get(row[5], row[5])
    return passages, syllabi, context_rows, review_rows


def add_sheet(workbook, name, columns, rows, frozen_columns=2, header_style=None,
              first_filter_column=0, course_border_color=None):
    sheet = workbook.add_worksheet(name)
    heading = workbook.add_format({
        "bold": True, "font_color": "white", "bg_color": "#24445D", "text_wrap": True,
        **(header_style or {}),
    })
    cell_style = {"text_wrap": True, "valign": "top"}
    course_styles = (
        workbook.add_format(cell_style),
        workbook.add_format({**cell_style, "bg_color": "#EAEAEA"}),
    )
    if course_border_color:
        bordered_course_styles = {
            (stripe, first, last): workbook.add_format({
                **cell_style, **shade,
                "left": 1, "right": 1, "top": int(first), "bottom": int(last),
                "border_color": course_border_color,
            })
            for stripe, shade in enumerate(({}, {"bg_color": "#EAEAEA"}))
            for first in (False, True)
            for last in (False, True)
        }
    sheet.write_row(0, 0, [label for label, _ in columns], heading)
    sheet.freeze_panes(1, frozen_columns)
    sheet.autofilter(0, first_filter_column, len(rows), len(columns) - 1)
    sheet.set_row(0, 29, heading if header_style else None)
    for index, (_, width) in enumerate(columns):
        sheet.set_column(index, index, width)
    course_column = next(index for index, (label, _) in enumerate(columns) if label == "Course")
    previous_course = None
    stripe = 1
    for index, row in enumerate(rows, 1):
        course = row[course_column]
        first_in_course = course != previous_course
        if first_in_course:
            stripe = 1 - stripe
            previous_course = course
        if any(isinstance(value, str) and len(value) > 32767 for value in row):
            raise ValueError(f"{name} row {index + 1} exceeds Excel's cell text limit.")
        row_style = course_styles[stripe]
        if course_border_color:
            last_in_course = index == len(rows) or rows[index][course_column] != course
            row_style = bordered_course_styles[stripe, first_in_course, last_in_course]
        sheet.write_row(index, 0, row, row_style)
        line_count = max(
            sum(max(1, len(wrap(line, max(int(width) - 4, 8)))) for line in str(value).splitlines())
            for value, (_, width) in zip(row, columns)
        )
        sheet.set_row(index, min(405, max(21, line_count * 15 + 6)))


def export(output, passages, syllabi, context_rows, review_rows, include_ambiguous):
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=output.parent, suffix=".xlsx", delete=False) as handle:
        temporary = Path(handle.name)
    try:
        with xlsxwriter.Workbook(temporary, {
            "strings_to_formulas": False, "strings_to_urls": False,
        }) as workbook:
            passage_columns = [
                ("Course", 20), ("Verbatim passage", 86), ("Heading or list introduction", 47),
                ("Source file or ZIP member", 49), ("Roster course", 20), ("Level", 11),
                ("Source location", 27), ("Linked guidance and status", 42), ("Context location", 25),
                ("Search match", 24), ("ZIP archive", 35), ("Passage ID", 31),
                ("Course identification status", 35), ("Course from document", 23),
                ("Course-like text in filename", 27),
            ]
            # Visible Passages columns from the edited Excel layout.
            layout = [
                (5, "Level", 5.1), (0, "Course", 20), (1, "Verbatim passage", 52.1),
                (2, "Heading", 24.4), (3, "Source file", 22.3), (6, "Source location", 18.6),
                (8, "Context location", 19.6), (11, "Passage ID", 34),
                (12, "ID status", 15.3), (13, "Course from document", 18.3),
                (14, "Course-like text in filename", 24.1),
            ]
            add_sheet(
                workbook, "Passages", [(label, width) for _, label, width in layout],
                [[row[index] for index, _, _ in layout] for row in passages],
                header_style={
                    "bg_color": "#808080", "font_size": 12, "left": 1, "right": 1,
                    "top": 1, "border_color": "#F2F2F2",
                },
                first_filter_column=1, course_border_color="#808080",
            )
            add_sheet(workbook, "Syllabi", [
                ("Course", 20), ("Level", 16), ("Search result", 22), ("Passage count", 13),
                ("Extraction notes", 35), ("Saved OCR", 38), ("Course match evidence", 42),
                ("Source file or ZIP member", 49), ("ZIP archive", 35), ("Syllabus ID", 31),
                ("Course identification status", 35), ("Course from document", 23),
                ("Course-like text in filename", 27), ("Roster course", 20),
                ("Course evidence type", 26), ("Course evidence location", 26),
                ("Course context count", 14), ("Needs review count", 14),
            ], syllabi)
            add_sheet(workbook, "Course context", [
                *passage_columns, ("Reason moved", 34),
            ], context_rows, frozen_columns=1)
            if not include_ambiguous:
                add_sheet(workbook, "Needs review", [
                    *passage_columns, ("Reason flagged", 36),
                ], review_rows, frozen_columns=1)
        os.replace(temporary, output)
    finally:
        with suppress(FileNotFoundError):
            temporary.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("search_report", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--ocr", action="append", type=Path, default=[], help="Saved OCR report to reference in the Syllabi tab.")
    parser.add_argument("--include-ambiguous", action="store_true",
                        help="Merge Needs review rows back into the Passages tab.")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".xlsx":
        parser.error("--output must end in .xlsx")
    search = read_json(args.search_report)
    intake = read_json(ROOT / search["intakeManifest"])
    ocr_files = {read_json(path)["source"]: str(path) for path in args.ocr}
    passages, syllabi, context_rows, review_rows = build_rows(
        search, intake, ocr_files, args.include_ambiguous
    )
    export(args.output, passages, syllabi, context_rows, review_rows, args.include_ambiguous)
    print(f"{args.output}: {len(passages)} passages, {len(context_rows)} course mentions, "
          f"{len(review_rows)} needs review, {len(syllabi)} distinct syllabi")


if __name__ == "__main__":
    main()
