"""Task 3 Reconcile: collect verified syllabus matches and remaining decisions."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from os.path import relpath
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from course_offerings import TERM_PREFIXES, load_offerings, offerings_snapshot, owning_unit_codes
from reconcile_workbook import build_workbook
from syllabus_metadata import CourseDirectory, normalize_section
from xlsx_rows import workbook_rows


RULESET_VERSION = 1


def reconcile(manifest, root, accepted_unknowns=None, *, roster=None):
    offerings = Path(manifest["course_offerings"])
    fingerprint, snapshot = roster if roster is not None else offerings_snapshot(offerings)
    if fingerprint != manifest["course_offerings_sha256"]:
        raise ValueError("Workday Course Offerings changed. Refresh Task 2 metadata first.")
    if manifest["pending_duplicate_cleanup"]:
        raise ValueError("Task 2 has duplicate copies awaiting review.")

    matched, outside = defaultdict(list), defaultdict(list)
    unknown, review = [], []
    seen = set()
    term = manifest["semester"]
    seasons = {prefix: season for season, prefix in TERM_PREFIXES.items()}
    semester = seasons[term[:-2]] + term[-2:]
    directory = CourseDirectory(Path(manifest["course_directory"]), semester, offerings, snapshot=snapshot)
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
        source = {"path": doc["source"]["path"], "sha256": doc["source"]["sha256"],
                  "json": artifact["path"], "markdown": markdown["path"]}
        for row in evidence["directory_matches"]:
            if row not in directory.rows.get(row["Course"], []):
                raise ValueError(f"Confirmed row differs from Workday: {row['Course']}-{row['Section']}")
            matched[row["Course"], row["Section"]].append(source)
        for course in evidence.get("confirmed_outside_offerings", []):
            if course in directory.rows:
                raise ValueError(f"Confirmed outside-roster code now exists in Workday: {course}")
            outside[course].append(source | {
                "explicit_workday_matches": evidence.get("user_decision", {}).get("coverage_sections", {})})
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

    return {"phase": "Task 3 Reconcile", "ruleset_version": RULESET_VERSION, "semester": semester,
            "workday_source": str(offerings), "workday_sha256": manifest["course_offerings_sha256"],
            "eligible_syllabi": len(seen),
            "confirmed_workday_sections": [
                {"course": course, "section": section, "syllabi": matched[course, section]}
                for course, section in sorted(matched)],
            "confirmed_syllabus_codes_outside_workday": [
                {"course": course, "syllabi": outside[course]} for course in sorted(outside)],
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


def markdown_report(result, manifest, workbook, destination, *, offered=None):
    if offered is None:
        _, offered, _ = load_offerings(Path(result["workday_source"]))
    units, _ = owning_unit_codes(offered)
    covered = {item["course"] for item in result["confirmed_workday_sections"]}
    by_unit = defaultdict(lambda: (set(), set()))
    totals = (set(), set())
    for section in offered:
        number = re.match(r"\d+", section.course.rsplit(" ", 1)[1])
        level = int(number[0]) >= 5000
        unit = units[section.unit]
        by_unit[unit][level].add(section.course)
        totals[level].add(section.course)

    sorted_units = sorted(by_unit, key=str.casefold)
    units_not_reporting = []
    for unit in sorted_units:
        undergraduate, graduate = by_unit[unit]
        courses = undergraduate | graduate
        if 100 * len(courses & covered) < 5 * len(courses):
            units_not_reporting.append(unit)

    reporting_list = ", ".join(units_not_reporting) or "None"

    def coverage(courses):
        return f"{len(courses & covered):,} of {len(courses):,}" if courses else "—"

    def ratio(numerator, denominator):
        return f"{numerator:,} of {denominator:,} ({numerator / denominator:.1%})" if denominator else "0 of 0"

    roster_sections = result["copy_status"]["yes"] + result["copy_status"]["no"]
    period = result["semester"]
    workbook_link = Path(relpath(workbook, destination.parent)).as_posix()
    lines = [f"# {period[:-2]} 20{period[-2:]} course reconciliation", "", "## Snapshot", "",
             f"- **{result['eligible_syllabi']:,} distinct syllabi** with verified Markdown and JSON copies.",
             f"- **{ratio(result['copy_status']['yes'], roster_sections)} Workday sections** have a confirmed pair.",
             f"- **{ratio(len(covered), len(totals[0] | totals[1]))} distinct Workday courses** have at least one confirmed section.",
             f"- **Units not reporting:** {reporting_list}",
             "", "## Workday coverage", "",
             "| Owning unit | Undergraduate courses | Graduate courses |", "| --- | ---: | ---: |"]
    lines.extend(f"| {unit} | {coverage(by_unit[unit][0])} | {coverage(by_unit[unit][1])} |"
                 for unit in sorted_units)
    lines.extend([f"| **Total** | **{coverage(totals[0])}** | **{coverage(totals[1])}** |", "",
                  f"A dash means the unit had zero offerings at that level. See the **reconcile** tab for section details. [Reconciled workbook](<{workbook_link}>)",
                  "", "## Syllabus courses outside Workday", ""])

    standalone, equivalents = [], []
    for entry in result["confirmed_syllabus_codes_outside_workday"]:
        course = entry["course"]
        options = defaultdict(set)
        for syllabus in entry["syllabi"]:
            for alternative, sections in syllabus["explicit_workday_matches"].items():
                options[alternative].update(sections)
        similar = {code for code in options if re.sub(r"[A-Z]+$", "", code) == re.sub(r"[A-Z]+$", "", course)}
        chosen = similar if len(similar) == 1 else set(options) if len(options) == 1 else set()
        if chosen:
            equivalents.append((course, ", ".join(f"{code}-{section}" for code in sorted(chosen)
                                                   for section in sorted(options[code]))))
        else:
            standalone.append(course)
    if standalone:
        lines.append("Confirmed syllabus codes with no direct Workday equivalent recorded: " + ", ".join(standalone) + ".")
    if equivalents:
        lines.extend(["", "| Syllabus code | Confirmed Workday equivalent |", "| --- | --- |"])
        lines.extend(f"| {course} | {workday} |" for course, workday in equivalents)

    missing = sum("missing_canonical_pair" in item["issues"] for item in result["needs_review"])
    accepted = sum(item.get("accepted", True) for item in result["section_unknown"])
    pending = len(result["section_unknown"]) - accepted
    lines.extend(["", "## Exceptions and completion", "",
                  f"- **{accepted:,}** syllabi have at least one accepted section unknown.",
                  f"- **{missing:,}** missing Markdown–JSON pairs and **{len(result['needs_review']):,}** open review items.",
                  f"- Task 2 consolidated {manifest['summary']['duplicate_intake_copies_omitted']:,} byte-identical intake copies. Board of Regents versions are excluded from coverage and syllabus statistics."])
    if pending:
        lines.insert(-2, f"- **{pending:,}** syllabi have new section unknowns pending review.")
    if result["needs_review"]:
        groups = defaultdict(list)
        for item in result["needs_review"]:
            key = tuple(sorted(item.get("courses", []))), tuple(sorted(item["issues"]))
            groups[key].append(item["path"])
        lines.extend(["", "## Open review", ""])
        for (courses, issues), paths in groups.items():
            heading = " · ".join(filter(None, (", ".join(courses), ", ".join(issues))))
            lines.extend([f"### {heading}", "", *(f"- {path}" for path in paths), ""])
    return "\n".join(lines) + "\n"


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
    workbook = root / f"data{manifest['semester']}reconciled{suffix}.xlsx"
    markdown = output.with_name(f"courses{manifest['semester']}reconciled{suffix}.md")
    if args.report_only:
        header, *rows = next(workbook_rows(workbook.read_bytes()))
        status = {(row["C"], normalize_section(row["D"])): row["M"] for row in rows if row.get("C")}
        if (header.get("M") != "Copied?" or {key for key, value in status.items() if value == "Yes"} != sections
                or len(status) != len(offered) or len(status) != sum(bool(row.get("C")) for row in rows)
                or status.keys() != {(row.course, normalize_section(row.section)) for row in offered}
                or any(value not in {"Yes", "No"} for value in status.values())):
            parser.error("The reconcile workbook differs from the current confirmed matches. Run full reconciliation first.")
        result["copy_status"] = {"yes": len(sections), "no": len(status) - len(sections), "workbook": str(workbook)}
        save_output(markdown, markdown_report(result, manifest, workbook, markdown, offered=offered).encode(),
                    preserve=bool(suffix))
        print(markdown)
        return
    if workbook.with_name("~$" + workbook.name).exists():
        parser.error(f"Close the output workbook in Excel before replacing it: {workbook}")
    workbook_data, count = build_workbook(Path(manifest["course_directory"]), sections)
    result["copy_status"] = {"yes": len(sections), "no": count - len(sections), "workbook": str(workbook)}
    prose = markdown_report(result, manifest, workbook, markdown, offered=offered)
    save_output(workbook, workbook_data, preserve=bool(suffix))
    save_output(output, (json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode(), preserve=bool(suffix))
    save_output(markdown, prose.encode(), preserve=bool(suffix))
    print(output)
    print(workbook)
    print(markdown)


if __name__ == "__main__":
    main()
