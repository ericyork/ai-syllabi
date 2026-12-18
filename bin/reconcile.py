"""Task 3 Reconcile: collect verified syllabus matches and remaining decisions."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from course_offerings import (
    TERM_PREFIXES, discussion_with_lecture, graduate_course, lecture_format, offerings_snapshot,
)
from coverage_report import publish_coverage
from organize_outputs import publish, rotate_runs
from output_archive import (
    archive_workbooks, archived_workbook, generated_files,
    publication_version,
)
from reconcile_workbook import build_workbook, coverage_status, verify_off_roster
from syllabus_metadata import CourseDirectory, normalize_section


RULESET_VERSION = 8


def cover_discussions(matched, directory_rows):
    for course, rows in directory_rows.items():
        lecture_courses = {course} if any(lecture_format(row["Format"]) for row in rows) else set()
        if graduate_course(course) or not lecture_courses:
            continue
        discussions = [row["Section"] for row in rows
                       if discussion_with_lecture(course, row["Format"], lecture_courses)]
        if not discussions:
            continue
        lecture_sources = [
            source | {"coverage_from_lecture": row["Section"]}
            for row in rows if lecture_format(row["Format"])
            for source in matched.get((course, row["Section"]), ())
        ]
        if lecture_sources:
            for section in discussions:
                matched.setdefault((course, section), lecture_sources)


def cancelled_syllabus_rows(course, doc, roster_units):
    metadata = doc["metadata"]
    decision = doc["metadata_evidence"]["user_decision"]
    details = decision.get("cancelled_details", {})
    sections = decision.get("sections", {}).get(course)
    if not sections:
        section = details.get("Section") or metadata["Section"] or "01"
        sections = section if isinstance(section, list) else [section]
    subject = course.rsplit(" ", 1)[0]
    units = roster_units[subject]
    unit = units.most_common(1)[0][0] if units else subject
    delivery = details.get("Delivery") or metadata["Delivery"] or "In-Person"
    fields = {
        "Owning Unit": unit, "Course": course, "Section Title": "", "Instructor": "", "Format": "Lecture",
        "Delivery": delivery, "Meeting Type": "Online" if delivery == "Online" else "Standard",
        "Meeting Pattern": "", "Semester": metadata["Semester"], "Enrolled": 0,
    }
    for field in ("Section Title", "Instructor", "Format", "Meeting Type", "Meeting Pattern"):
        value = details.get(field) or metadata[field]
        if value:
            fields[field] = " · ".join(value) if isinstance(value, list) else value
    return [fields | {"Section": section} for section in sections]


def reconcile(manifest, root, accepted_unknowns=None, *, roster=None):
    offerings = Path(manifest["course_offerings"])
    fingerprint, snapshot = roster if roster is not None else offerings_snapshot(offerings)
    if fingerprint != manifest["course_offerings_sha256"]:
        raise ValueError("Workday Course Offerings changed. Refresh Task 2 metadata first.")
    if manifest["pending_duplicate_cleanup"]:
        raise ValueError("Task 2 has duplicate copies awaiting review.")

    matched, outside = defaultdict(list), defaultdict(list)
    cancelled, outside_las = {}, {}
    unknown, review = [], []
    seen = set()
    term = manifest["semester"]
    seasons = {prefix: season for season, prefix in TERM_PREFIXES.items()}
    semester = seasons[term[:-2]] + term[-2:]
    directory = CourseDirectory(archived_workbook(Path(manifest["course_directory"])), semester, offerings,
                                snapshot=snapshot)
    roster_units = defaultdict(Counter)
    for code, rows in directory.rows.items():
        roster_units[code.rsplit(" ", 1)[0]].update(row["Owning Unit"] for row in rows)
    source_only = directory.concordance["only_in_offerings"]
    directory_only = directory.concordance["only_in_directory"]
    normalized = {(course, normalize_section(section)) for course, section in source_only}
    if (len(normalized) != len(source_only) or len(normalized) != len(directory_only)
            or normalized != {(course, normalize_section(section)) for course, section in directory_only}):
        raise ValueError("The processed offerings workbook and Workday disagree on section IDs.")

    for entry in manifest["documents"]:
        if entry["status"] not in {"saved", "already_present"}:
            raise ValueError(f"Task 2 has an unresolved document: {entry['source']['path']}")
        if not entry["include_in_statistics"]:
            continue
        artifact = entry["outputs"]["json"]
        markdown = entry["outputs"]["markdown"]
        if not (root / artifact["path"]).is_file() or not (root / markdown["path"]).is_file():
            review.append({"path": entry["source"]["path"], "issues": ["missing_canonical_pair"]})
            continue
        if sha256((root / markdown["path"]).read_bytes()).hexdigest() != markdown["sha256"]:
            raise ValueError(f"Canonical Markdown changed: {markdown['path']}")
        data = (root / artifact["path"]).read_bytes()
        if sha256(data).hexdigest() != artifact["sha256"]:
            raise ValueError(f"Canonical JSON changed: {artifact['path']}")
        doc = json.loads(data)
        if doc["source"] != entry["source"] or doc["source"]["sha256"] in seen:
            raise ValueError(f"Inconsistent canonical source: {artifact['path']}")
        seen.add(doc["source"]["sha256"])
        if doc["metadata"]["Semester"] != semester or not doc["include_in_statistics"]:
            raise ValueError(f"Inconsistent reporting metadata: {artifact['path']}")
        evidence = doc["metadata_evidence"]
        decision = evidence.get("user_decision") or evidence.get("source_review", {})
        directed = decision.get("coverage_by_user_direction", {})
        source = {"path": doc["source"]["path"], "sha256": doc["source"]["sha256"],
                  "json": artifact["path"], "markdown": markdown["path"]}
        outside_las_only = decision.get("off_roster_status") == "OutsideLAS"
        if outside_las_only and (evidence["directory_matches"] or not evidence.get("confirmed_outside_offerings")):
            raise ValueError(f"Review OutsideLAS decision against the current roster: {source['path']}")
        for row in evidence["directory_matches"]:
            if row not in directory.rows.get(row["Course"], []):
                raise ValueError(f"Confirmed row differs from Workday: {row['Course']}-{row['Section']}")
            counted = row["Section"] in directed.get(row["Course"], [])
            matched[row["Course"], row["Section"]].append(
                source | {"coverage_by_user_direction": True} if counted else source)
        for course in evidence.get("confirmed_outside_offerings", []):
            if course in directory.rows:
                raise ValueError(f"Confirmed outside-roster code now exists in Workday: {course}")
            x_matches = evidence.get("workday_x_equivalents", {}).get(course)
            equivalents = {course + "X": x_matches} if x_matches else decision.get("coverage_sections", {})
            record = source | {"explicit_workday_matches": equivalents}
            if note := decision.get("off_roster_review_note"):
                record["off_roster_review_note"] = note
            outside[course].append(record)
            if outside_las_only:
                details = decision["outside_las_details"]
                row = {"Owning Unit": "", "Course": course, "Section": "", "Section Title": "",
                       "Instructor": "", "Format": "", "Delivery": "", "Meeting Type": "",
                       "Meeting Pattern": "", "Semester": semester, "Enrolled": ""}
                for field in ("Section", "Section Title", "Instructor", "Meeting Pattern"):
                    row[field] = details.get(field, "")
                key = course, normalize_section(row["Section"])
                group = outside_las.setdefault(key, row | {"syllabi": []})
                if any(group[field] != value for field, value in row.items()):
                    raise ValueError(f"Conflicting OutsideLAS details for {key}")
                group["syllabi"].append(source)
            if not equivalents and decision.get("off_roster_status") == "cancelled":
                for row in cancelled_syllabus_rows(course, doc, roster_units):
                    key = row["Course"], normalize_section(row["Section"])
                    record = cancelled.setdefault(key, row | {"syllabi": []})
                    record["syllabi"].append(source)
        issues = [issue for issue in evidence["issues"] if issue != "section_unresolved"]
        courses = evidence["sections_unconfirmed_for"]
        if courses:
            accepted = accepted_unknowns is None or (source["sha256"], tuple(sorted(courses))) in accepted_unknowns
            unknown.append(source | {"courses": courses, "accepted": accepted})
            if not accepted:
                issues.append("section_unresolved")
        issues = list(dict.fromkeys([*issues, *doc["review_flags"]]))
        if issues:
            courses = doc["metadata"]["Course"]
            review.append(source | {"issues": issues, "courses": [courses] if isinstance(courses, str) else courses or []})

    cover_discussions(matched, directory.rows)
    return {"phase": "Task 3 Reconcile", "ruleset_version": RULESET_VERSION, "semester": semester,
            "workday_source": str(offerings), "workday_sha256": manifest["course_offerings_sha256"],
            "eligible_syllabi": len(seen),
            "confirmed_workday_sections": [
                {"course": course, "section": section, "syllabi": matched[course, section]}
                for course, section in sorted(matched)],
            "confirmed_syllabus_codes_outside_workday": [
                {"course": course, "syllabi": outside[course]} for course in sorted(outside)],
            "cancelled_sections": [cancelled[key] for key in sorted(cancelled)],
            "outside_las_sections": [outside_las[key] for key in sorted(outside_las)],
            "section_unknown": unknown, "needs_review": review}


def save_output(output, content, preserve=False):
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=output.parent, delete=False) as handle:
        staged = Path(handle.name)
    try:
        staged.write_bytes(content)
        if staged.read_bytes() != content:
            raise OSError(f"Output failed read-back verification: {output}")
        if preserve:
            if output.is_file() and output.read_bytes() == content:
                return
            output.hardlink_to(staged)
        else:
            staged.replace(output)
    finally:
        staged.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="Task 2 Duplicate run manifest")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--version", help="Append this timestamp to the reconciliation filenames.")
    parser.add_argument("--previous-reconciliation", type=Path, help="Carry forward accepted section unknowns from this report.")
    parser.add_argument("--report-only", action="store_true", help="Write the Markdown report from the current reconcile workbook.")
    args = parser.parse_args()
    if args.version and not re.fullmatch(r"[a-z]{3}-\d{2}-\d{2}_(?:[1-9]|1[0-2])-[0-5]\d[ap]m", args.version):
        parser.error("Use a version such as dec-14-26_3-30pm.")
    manifest = json.loads(args.manifest.read_bytes())
    root = Path(manifest["output"])
    suffix = f"_{args.version}" if args.version else ""
    accepted_unknowns = None
    if suffix or args.previous_reconciliation:
        baseline = args.previous_reconciliation or args.manifest.with_name(f"reconciliation-{manifest['semester']}.json")
        prior = json.loads(baseline.read_bytes()) if baseline.is_file() or args.previous_reconciliation else {}
        accepted_unknowns = {(item["sha256"], tuple(sorted(item["courses"]))) for item in prior.get("section_unknown", [])
                             if item.get("accepted", True)}
    roster = offerings_snapshot(Path(manifest["course_offerings"]))
    _, offered, _ = roster[1]
    result = reconcile(manifest, root, accepted_unknowns, roster=roster)
    output = args.output or args.manifest.with_name(f"reconciliation-{manifest['semester']}{suffix}.json")
    if output.resolve() == args.manifest.resolve():
        parser.error("Choose an output path separate from the input manifest.")
    sections = {(row["course"], normalize_section(row["section"])) for row in result["confirmed_workday_sections"]}
    term = manifest["semester"]
    if args.report_only and not suffix:
        workbooks = generated_files(root, f"data{term}reconciled", ".xlsx")
        if not workbooks:
            parser.error("Run full reconciliation to publish the workbook first.")
        workbook = max(workbooks, key=lambda path: (path.stat().st_mtime_ns, path.name))
    else:
        artifact_suffix = suffix or f"_{publication_version()}"
        workbook = root / f"data{term}reconciled{artifact_suffix}.xlsx"
    if args.report_only:
        workbook = archived_workbook(workbook)
        try:
            status = coverage_status(workbook.read_bytes())
        except (OSError, ValueError, KeyError) as error:
            parser.error(f"{error} Run full reconciliation first.")
        if ({key for key, value in status.items() if value == "Yes"} != sections
                or status.keys() != {(row.course, normalize_section(row.section)) for row in offered}):
            parser.error("The reconcile workbook differs from the current confirmed matches. Run full reconciliation first.")
        verify_off_roster(workbook.read_bytes(), result["cancelled_sections"], result["outside_las_sections"])
        result["copy_status"] = {"yes": len(sections), "no": len(status) - len(sections), "workbook": str(workbook)}
        print(publish_coverage(root, term, offered, result, publication_version(),
                               historical=workbook.parent != root))
        return
    if workbook.with_name("~$" + workbook.name).exists():
        parser.error(f"Close the output workbook in Excel before replacing it: {workbook}")
    processed = archived_workbook(Path(manifest["course_directory"]))
    workbook_data, count = build_workbook(
        processed, sections, result["cancelled_sections"], result["outside_las_sections"])
    result["copy_status"] = {"yes": len(sections), "no": count - len(sections), "workbook": str(workbook)}
    stamp = artifact_suffix[1:]
    result["coverage_report"] = str(root / f"coverage{term}_{stamp}.md")
    save_output(workbook, workbook_data, preserve=True)
    save_output(output, (json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode(), preserve=bool(suffix))
    markdown = publish_coverage(root, term, offered, result, stamp)
    if processed.parent == root:
        archive_workbooks(processed, f"offerings{term}processed")
    archive_workbooks(workbook, f"data{term}reconciled")
    publish(term, "Reconciled courses.xlsx", workbook)
    if processed.parent == root:
        publish(term, "Course directory.xlsx", processed)
    rotate_runs(term)
    print(output)
    print(workbook)
    print(markdown)


if __name__ == "__main__":
    main()
