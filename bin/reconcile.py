"""Task 3 Reconcile: collect verified syllabus matches and remaining decisions."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from syllabus_metadata import CourseDirectory


RULESET_VERSION = 1


def reconcile(manifest, root):
    offerings = Path(manifest["course_offerings"])
    if sha256(offerings.read_bytes()).hexdigest() != manifest["course_offerings_sha256"]:
        raise ValueError("Workday Course Offerings changed. Refresh Task 2 metadata first.")
    if manifest["pending_duplicate_cleanup"]:
        raise ValueError("Task 2 has duplicate copies awaiting review.")

    matched, outside = defaultdict(list), defaultdict(list)
    unknown, review = [], []
    seen = set()
    semester = None
    eligible = []
    for entry in manifest["documents"]:
        if entry["status"] not in {"saved", "already_present"}:
            raise ValueError(f"Task 2 has an unresolved document: {entry['source']['path']}")
        if not entry["include_in_statistics"]:
            continue
        artifact = entry["outputs"]["json"]
        data = (root / artifact["path"]).read_bytes()
        if sha256(data).hexdigest() != artifact["sha256"]:
            raise ValueError(f"Canonical JSON changed: {artifact['path']}")
        doc = json.loads(data)
        if doc["source"] != entry["source"] or doc["source"]["sha256"] in seen:
            raise ValueError(f"Inconsistent canonical source: {artifact['path']}")
        seen.add(doc["source"]["sha256"])
        semester = semester or doc["metadata"]["Semester"]
        if doc["metadata"]["Semester"] != semester or not doc["include_in_statistics"]:
            raise ValueError(f"Inconsistent reporting metadata: {artifact['path']}")
        eligible.append((doc, artifact["path"]))

    if not semester:
        raise ValueError("No reporting-eligible syllabi in the manifest.")
    directory = CourseDirectory(Path(manifest["course_directory"]), semester, offerings)
    for doc, artifact in eligible:
        evidence = doc["metadata_evidence"]
        source = {"path": doc["source"]["path"], "sha256": doc["source"]["sha256"], "json": artifact}
        for row in evidence["directory_matches"]:
            if row not in directory.rows.get(row["Course"], []):
                raise ValueError(f"Confirmed row differs from Workday: {row['Course']}-{row['Section']}")
            matched[row["Course"], row["Section"]].append(source)
        for course in evidence.get("confirmed_outside_offerings", []):
            if course in directory.rows:
                raise ValueError(f"Confirmed outside-roster code now exists in Workday: {course}")
            outside[course].append(source | {
                "explicit_workday_matches": evidence.get("user_decision", {}).get("coverage_sections", {})})
        if evidence["sections_unconfirmed_for"]:
            unknown.append(source | {"courses": evidence["sections_unconfirmed_for"]})
        issues = [issue for issue in evidence["issues"] if issue != "section_unresolved"]
        if issues:
            review.append(source | {"issues": issues})

    return {"phase": "Task 3 Reconcile", "ruleset_version": RULESET_VERSION, "semester": semester,
            "workday_source": str(offerings), "workday_sha256": manifest["course_offerings_sha256"],
            "eligible_syllabi": len(eligible),
            "confirmed_workday_sections": [
                {"course": course, "section": section, "syllabi": matched[course, section]}
                for course, section in sorted(matched)],
            "confirmed_syllabus_codes_outside_workday": [
                {"course": course, "syllabi": outside[course]} for course in sorted(outside)],
            "section_unknown": unknown, "needs_review": review}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="Task 2 Duplicate run manifest")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_bytes())
    result = reconcile(manifest, Path(manifest["output"]))
    output = args.output or args.manifest.with_name(f"reconciliation-{manifest['semester']}.json")
    if output.resolve() == args.manifest.resolve():
        parser.error("Choose an output path separate from the input manifest.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=output.parent, delete=False) as handle:
        staged = Path(handle.name)
    try:
        staged.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if json.loads(staged.read_bytes()) != result:
            raise OSError("Reconciliation output failed read-back verification.")
        staged.replace(output)
    finally:
        staged.unlink(missing_ok=True)
    print(output)


if __name__ == "__main__":
    main()
