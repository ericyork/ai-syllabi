"""Task 2 Duplicate: Build mirrored canonical Markdown and JSON copies of semester syllabi."""

import argparse
import inspect
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import file_digest, sha256
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory
from time import perf_counter
import unicodedata
from zipfile import BadZipFile, ZipFile

from corpus_store import read_snapshot, save_snapshot
from course_offerings import OFFERINGS_NAME, TERM_PREFIXES, UNIT_KEY, find_offerings, latest_course_directory, offerings_snapshot
from syllabus_formats import MAX_MEMBER_BYTES, extract, legacy_visible_text_coverage, word_blocks
from syllabus_metadata import CourseDirectory, opening_lines
from table_headings import pdf_headings, word_heading


ROOT = Path(__file__).resolve().parents[1]
DECISIONS = Path(__file__).with_name("syllabus-decisions.json")
FORMATS = {ext: order for order, ext in enumerate(
    (".doc", ".pdf", ".docx", ".dotx", ".docm", ".dotm", ".dot", ".rtf", ".odt"))}
EXCLUDED = {".xls", ".xlsx", ".xlsm", ".xlsb", ".ods", ".csv", ".tsv", ".numbers",
            ".png", ".jpeg", ".jpg", ".gif", ".svg", ".tif", ".tiff", ".heic", ".heif",
            ".webp", ".bmp", ".ico", ".eps", ".avif", ".jfif", ".psd"}
TERM_NAMES = {"f": "Fall", "fall": "Fall", "s": "Spring", "spring": "Spring",
              "su": "Summer", "summer": "Summer", "w": "Winter", "winter": "Winter"}
REGENTS_LABEL = re.compile(r"(?<![A-Za-z0-9])(?:board[\s_.-]*of[\s_.-]*regents(?![A-Za-z0-9])|"
                           r"bor(?=$|[^A-Za-z]|syll))", re.I)
REGENTS_TITLE = re.compile(r"\b(?:syllabus|template)\b", re.I)
PUBLIC_TITLE = re.compile(r"^\s*(?:public|short(?:[ -]form)?)\s+syllabus\b", re.I)
ACCEPTED_EXTRACTION_FLAGS = {
    "verify_word_layout_and_nontext_content", "verify_word_conversion", "verify_pdf_reading_order",
    "page_with_sparse_text_check_for_ocr", "page_without_text_check_for_ocr",
}
# The last geometry-enabled reader produced the same source text and locators.
LEGACY_TEXT_RECIPE = "5c526f22e07700c8f0ad63a782be95fe841aae162c7fea63da05cf6ea27495a3"
LEGACY_PDF_RECIPE = "bdd22732500267149996b8d69d41d55451cda8a5f1412f2c5343d65236eb327e"


def semester_code(intake, explicit):
    label = (explicit or intake.name.removeprefix("intake-")).lower()
    match = re.fullmatch(r"(\d{2}|\d{4})[ _-]*([a-z]+)|([a-z]+)[ _-]*(\d{2}|\d{4})", label)
    if not match or (match[2] or match[3]) not in TERM_NAMES:
        raise ValueError("Supply a semester such as F26, S27, Su27, or W27 with --semester.")
    year = (match[1] or match[4])[-2:]
    season = TERM_NAMES[match[2] or match[3]]
    return TERM_PREFIXES[season] + year, season + year


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def file_stamp(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode):
        raise OSError(f"Expected a regular source file: {path}")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def fingerprint_source(path):
    before = file_stamp(path)
    fingerprint = digest(path)
    if file_stamp(path) != before:
        raise OSError(f"Source changed during fingerprinting: {path}")
    return fingerprint, before


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def save(path, content, preserve=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        staged = Path(handle.name)
    try:
        staged.write_bytes(content)
        if staged.read_bytes() != content:
            raise OSError(f"Read-back differs: {path}")
        if preserve:
            path.hardlink_to(staged)
        else:
            staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)


@contextmanager
def run_lock(work):
    work.mkdir(parents=True, exist_ok=True)
    lock = work / ".running"
    try:
        lock.mkdir()
    except FileExistsError as error:
        raise ValueError(f"Task 2 already has a run lock at {lock}.") from error
    try:
        yield
    finally:
        lock.rmdir()


def tree(root):
    directories, files = [], []
    for directory, subdirs, names in root.walk(follow_symlinks=False):
        subdirs[:] = sorted(name for name in subdirs if name not in {"__MACOSX", ".AppleDouble"}
                           and not name.startswith("."))
        directories.extend((directory / name).relative_to(root).as_posix() for name in subdirs)
        files.extend(directory / name for name in sorted(names))
    return sorted(directories), sorted(files)


def spelling(path):
    return unicodedata.normalize("NFC", path.as_posix()).casefold()


def stage_zip(archive, stage):
    hashes = {}
    objects = {}
    with ZipFile(archive) as package:
        for member in package.infolist():
            name = member.orig_filename
            path = PurePosixPath(name)
            mode = stat.S_IFMT(member.external_attr >> 16)
            if (not path.parts or path.is_absolute() or ".." in path.parts or "\\" in name or
                    ":" in path.parts[0] or "\0" in name or
                    mode not in {0, stat.S_IFREG, stat.S_IFDIR} or member.file_size > MAX_MEMBER_BYTES):
                raise ValueError(f"Unsafe archive entry {name!r}.")
            for parent in [*reversed(path.parents[:-1]), path]:
                key = spelling(parent)
                is_dir = parent != path or member.is_dir()
                existing = objects.get(key)
                if existing and (existing != (parent, is_dir) or not is_dir):
                    raise ValueError(f"Colliding archive entry {name!r}.")
                objects[key] = (parent, is_dir)
            destination = stage.joinpath(*path.parts)
            if member.is_dir():
                destination.mkdir(parents=True, exist_ok=True)
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            expected = sha256()
            with package.open(member) as stream, destination.open("xb") as output:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    expected.update(chunk)
                    output.write(chunk)
            if destination.stat().st_size != member.file_size or digest(destination) != expected.hexdigest():
                raise OSError(f"Archive read-back differs: {name!r}.")
            hashes[path.as_posix()] = expected.hexdigest()
    return hashes


def expand_archives(intake, work, journal, clean):
    log = json.loads(journal.read_bytes()) if journal.is_file() else {}
    results, seen = [], set()
    verified_members = {}
    while True:
        _, paths = tree(intake)
        candidates = [path for path in paths if path.suffix.lower() == ".zip" and path not in seen
                      and path.is_file() and not path.is_symlink() and not path.name.startswith(".")]
        if not candidates:
            return log, results, verified_members
        for archive in candidates:
            seen.add(archive)
            relative = archive.relative_to(intake).as_posix()
            destination = archive.with_suffix("")
            if destination == archive or destination.is_symlink():
                results.append({"path": relative, "status": "unresolved", "reason": "Unsafe ZIP destination"})
                continue
            try:
                before, stamp = fingerprint_source(archive)
                reused = destination.exists()
                if reused:
                    previous = log.get(relative, {})
                    hashes = previous.get("members")
                    if (not isinstance(hashes, dict) or previous.get("sha256") != before
                            or previous.get("directory") != destination.relative_to(intake).as_posix()):
                        raise FileExistsError(f"Archive destination already exists: {destination}")
                else:
                    with TemporaryDirectory(dir=work, prefix="zip-") as temporary:
                        staged = Path(temporary) / "members"
                        staged.mkdir()
                        hashes = stage_zip(archive, staged)
                        if file_stamp(archive) != stamp:
                            raise OSError("Archive changed during unpacking.")
                        log[relative] = {"sha256": before, "directory": destination.relative_to(intake).as_posix(),
                                         "members": hashes}
                        save(journal, json_bytes(log))
                        staged.rename(destination)
                archive_members = {}
                for member, value in hashes.items():
                    name = PurePosixPath(member)
                    target = destination / name
                    if (not name.parts or name.is_absolute() or ".." in name.parts
                            or any(parent.is_symlink() for parent in [target, *target.parents]
                                   if parent.is_relative_to(destination))):
                        raise OSError(f"Unsafe archive member path: {member}")
                    fingerprint, member_stamp = fingerprint_source(target)
                    if fingerprint != value:
                        raise OSError(f"Archive member differs from the verified source: {member}")
                    archive_members[target] = fingerprint, member_stamp
                if file_stamp(archive) != stamp or (clean and digest(archive) != before):
                    raise OSError("Archive changed during verification.")
                if clean:
                    archive.unlink()
                verified_members.update(archive_members)
                results.append({"path": relative, "status": "already_present" if reused else "unpacked", "removed_zip": clean,
                                "directory": log[relative]["directory"], "files": len(hashes)})
            except Exception as error:
                results.append({"path": relative, "status": "unresolved", "reason": str(error)})


def archive_origins(log):
    origins = {}
    for archive, entry in log.items():
        for member, fingerprint in entry["members"].items():
            origins[f'{entry["directory"]}/{member}'] = {"archive": archive, "archive_member": member,
                                                          "archive_sha256": entry["sha256"],
                                                          "archive_member_sha256": fingerprint}
    return origins


def location(block):
    return {name: block[name] for name in ("part", "paragraph", "page") if name in block}


def body_text(block):
    native = block["text"]
    ocr = block.get("ocr", {}).get("text", "")
    if not native.strip():
        return ocr
    if ocr and " ".join(ocr.split()).casefold() != " ".join(native.split()).casefold():
        return native + "\n\n" + ocr
    return native


def document_sections(blocks):
    sections = []
    for block in blocks:
        previous_part = sections[-1]["location"].get("part") if sections else None
        starts = (not sections or block.get("heading_level") or "page" in block or
                  block.get("part") != previous_part)
        if starts:
            heading = block["text"].strip() if block.get("heading_level") else None
            sections.append({"ordinal": len(sections) + 1, "heading": heading,
                             "heading_level": block.get("heading_level"),
                             "location": location(block), "blocks": []})
        sections[-1]["blocks"].append(block)
    for section in sections:
        section["text"] = "\n\n".join(text for block in section["blocks"] if
                                       (text := body_text(block)))
    return sections


def fence(text):
    length = max((len(match[0]) for match in re.finditer(r"`+", text)), default=0)
    marker = "`" * max(3, length + 1)
    return f"{marker}text\n{text}\n{marker}"


def table_label(table):
    return ", ".join(table["headings"]) + " (Table)"


def annotate_lines(text, tables):
    labels = defaultdict(list)
    for table in tables:
        labels[table["line"]].append(table_label(table))
    return "\n".join(line for number, text_line in enumerate(text.split("\n"), 1)
                     for line in [*labels[number], text_line])


def markdown(doc):
    front = {**doc["metadata"], "Source File": doc["source"]["path"], "SHA-256": doc["source"]["sha256"],
             "Academic Level": doc["academic_level"], "Syllabus Type": doc["syllabus_type"],
             "Include in Statistics": doc["include_in_statistics"]}
    yaml = [f"{json.dumps(key, ensure_ascii=False)}: {json.dumps(value, ensure_ascii=False)}"
            for key, value in front.items()]
    chunks = ["---\n" + "\n".join(yaml) + "\n---"]
    word_tables, pdf_tables = defaultdict(list), defaultdict(list)
    for table in doc["table_headings"]:
        if "page" in table:
            pdf_tables[table["page"], table["source"]].append(table)
        else:
            word_tables[table["part"], table["paragraph"]].append(table)
    for section in doc["sections"]:
        loc = section["location"]
        if section["heading"]:
            heading = " ".join(section["heading"].splitlines())
            if heading:
                chunks.append("#" * min(section["heading_level"], 6) + " " + heading)
        elif "page" in loc:
            chunks.append(f"## Page {loc['page']}")
        elif loc.get("part") and loc["part"] != "word/document.xml":
            label = Path(loc["part"]).stem
            chunks.append("## " + label.replace("footnotes", "Footnotes").replace("endnotes", "Endnotes"))
        for block in section["blocks"]:
            text = block["text"]
            page = block.get("page")
            markers = word_tables[block.get("part"), block.get("paragraph")]
            chunks.extend(table_label(table) for table in markers)
            if text.strip() and not block.get("heading_level"):
                chunks.append(fence(annotate_lines(text, pdf_tables[page, "text"])) if page else text)
            ocr = block.get("ocr", {}).get("text")
            if ocr and " ".join(ocr.split()).casefold() != " ".join(text.split()).casefold():
                chunks.append(f"<!-- OCR from source page {page} -->\n\n" +
                              fence(annotate_lines(ocr, pdf_tables[page, "ocr"])))
            links = []
            for link in block["links"]:
                url = link.get("url")
                if not url:
                    continue
                label = " ".join((link.get("label") or url).split())
                label = label.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")
                target = url.replace("<", "%3C").replace(">", "%3E").replace("\n", "%0A")
                links.append(f"[{label}](<{target}>)")
            if links:
                chunks.append(" · ".join(dict.fromkeys(links)))
    return ("\n\n".join(chunks) + "\n").encode()


def is_board_of_regents(source, blocks):
    if REGENTS_LABEL.search(source.stem):
        return True
    opening = [line for line, _ in opening_lines(blocks)[:15]]
    for line in opening:
        label = REGENTS_LABEL.search(line)
        if not label:
            continue
        prefix = line[:label.start()].strip(" \t-–—:([")
        if not prefix and (REGENTS_TITLE.search(line) or REGENTS_LABEL.fullmatch(line)):
            return True
        if re.fullmatch(r"(?:(?:public|course|short(?:[ -]form)?)\s+)?syllabus", prefix, re.I):
            return True
    # Folder membership is weaker evidence. The short public edition is often
    # titled just "Public Syllabus" and only the intake folder names the template.
    return any(REGENTS_LABEL.search(part) for part in source.parts[:-1]) and (
        any(PUBLIC_TITLE.match(line) for line in opening) or
        sum(len(block["text"].split()) for block in blocks) <= 750
    )


def apply_document_policy(doc, source, blocks, original, decision=None):
    bor = is_board_of_regents(source, blocks)
    doc["syllabus_type"] = "board_of_regents" if bor else "standard"
    parent = (decision or {}).get("supplement_to")
    if parent:
        doc["syllabus_type"] = "supplement"
        doc["supplement_to"] = parent
    else:
        doc.pop("supplement_to", None)
    withdrawn = (decision or {}).get("exclude_from_semester") == doc["metadata"]["Semester"]
    if withdrawn:
        doc["syllabus_type"] = "withdrawn"
        doc["exclusion_reason"] = decision["reason"]
    else:
        doc.pop("exclusion_reason", None)
    doc["include_in_statistics"] = not (bor or parent or withdrawn)
    if doc["include_in_statistics"] and (decision or {}).get("coverage_only_semester") == doc["metadata"]["Semester"]:
        doc["syllabus_type"] = "coverage_only"
        doc["include_in_statistics"] = bool(doc["metadata_evidence"]["directory_matches"])
    extraction_flags = doc.get("extraction_flags", doc["review_flags"])
    doc["extraction_flags"] = extraction_flags
    accepted = ACCEPTED_EXTRACTION_FLAGS.copy()
    extraction_review = (decision or {}).get("extraction_review", {})
    if extraction_review:
        doc["extraction_review"] = extraction_review
        accepted.update(extraction_review)
    else:
        doc.pop("extraction_review", None)
    if original.suffix.lower() == ".doc" and "verify_word_conversion" in extraction_flags:
        if "legacy_word_verification" not in doc and shutil.which("textutil"):
            try:
                coverage = legacy_visible_text_coverage(original, blocks)
            except (OSError, UnicodeError, subprocess.SubprocessError):
                coverage = None
            if coverage is not None:
                doc["legacy_word_verification"] = {
                    "method": "textutil visible-token comparison excluding hyperlink instructions",
                    "source_token_coverage": round(coverage, 4),
                    "status": "verified" if coverage >= 0.95 else "needs_review"}
        if doc.get("legacy_word_verification", {}).get("status") == "verified":
            accepted.update({"legacy_text_comparison_needs_review", "legacy_text_comparison_unavailable"})
    if not doc["include_in_statistics"]:
        evidence = doc["metadata_evidence"]
        for key in ("directory_candidates", "unmatched_courses", "unmatched_sections",
                    "sections_unconfirmed_for", "section_instructor_conflicts"):
            evidence.pop(key, None)
        evidence["issues"] = []
        doc["review_flags"] = []
    else:
        doc["review_flags"] = [flag for flag in extraction_flags if flag not in accepted]
        doc["accepted_extraction_flags"] = [flag for flag in extraction_flags if flag in accepted]
    return doc


def cache_evidence(doc, key, *, replace=False):
    flags = doc["extraction_flags"]
    if not any("failed" in flag or "unavailable" in flag for flag in flags):
        raw = {"review_flags": flags, "sections": doc["sections"], "table_headings": doc["table_headings"]}
        if "legacy_word_verification" in doc:
            raw["legacy_word_verification"] = doc["legacy_word_verification"]
        save_snapshot("evidence", key, raw, replace=replace)


def extract_file(path, source, directory, identity, decision, extraction_key, legacy_key, refresh=False):
    raw = None if refresh else read_snapshot("evidence", extraction_key)
    from_legacy = raw is None and not refresh
    if from_legacy:
        raw = read_snapshot("evidence", legacy_key)
    action = "evidence_cache" if raw is not None else "extracted"
    if raw is None:
        blocks, flags, headings = word_blocks(path) if not path.suffix and identity["format"] == ".docx" else extract(path)
        if digest(path) != identity["sha256"]:
            raise OSError("Source changed during extraction.")
        if not any(body_text(block).strip() for block in blocks):
            raise ValueError("No readable text was recovered.")
        raw = {"review_flags": flags, "sections": document_sections(blocks), "table_headings": headings}
    doc = dict.fromkeys(("schema_version", "source", "metadata", "metadata_evidence", "academic_level"))
    doc.update(schema_version=1, source=identity, **raw)
    doc = resolve_document(doc, source, directory, path, decision)
    if action == "extracted" or from_legacy:
        cache_evidence(doc, extraction_key, replace=refresh)
    return doc, action


def reuse_metadata(output, old, source, directory, original, decision=None, *, seed_key=None):
    doc = json.loads((output / old["outputs"]["json"]["path"]).read_bytes())
    if doc["source"]["path"] != source.as_posix() or doc["source"]["sha256"] != old["source"]["sha256"]:
        raise ValueError("Saved source identity differs from the manifest.")
    doc = resolve_document(doc, source, directory, original, decision)
    if seed_key and read_snapshot("evidence", seed_key) is None:
        cache_evidence(doc, seed_key)
    return doc


def resolve_document(doc, source, directory, original, decision):
    blocks = [block for section in doc["sections"] for block in section["blocks"]]
    metadata, evidence, level = directory.identify(source, blocks, decision)
    doc.update({"metadata": metadata, "metadata_evidence": evidence, "academic_level": level})
    legacy = doc.pop("tables", [])
    if source.suffix.lower() == ".pdf":
        doc["table_headings"] = list(pdf_headings(blocks))
        flags = doc.get("extraction_flags", doc["review_flags"])
        doc["extraction_flags"] = [flag for flag in flags if not flag.startswith((
            "pdf_table_", "verify_pdf_table_continuation"))]
    elif "table_headings" not in doc:
        doc["table_headings"] = [label for table in legacy if "part" in table
                                 and (label := word_heading(table["part"], table["rows"]))]
    return apply_document_policy(doc, source, blocks, original, decision)


def reuse_pair(output, old, same_bytes):
    artifacts = old.get("outputs", {})
    complete = set(artifacts) == {"json", "markdown"}
    for artifact in artifacts.values():
        target = output / artifact["path"]
        if not target.is_file():
            complete = False
        elif digest(target) != artifact["sha256"]:
            raise ValueError(f"Saved artifact has local changes: {artifact['path']}")
    return complete and same_bytes


def matching_signature(offerings_hash):
    modules = ("syllabus_metadata.py", "course_offerings.py", "xlsx_rows.py", "table_headings.py")
    code = b"".join(Path(__file__).with_name(name).read_bytes() for name in modules)
    functions = (resolve_document, apply_document_policy, is_board_of_regents, opening_lines,
                 markdown, table_label, annotate_lines, fence, body_text)
    rules = "".join(inspect.getsource(function) for function in functions).encode()
    constants = [sorted(ACCEPTED_EXTRACTION_FLAGS), REGENTS_LABEL.pattern, REGENTS_TITLE.pattern, PUBLIC_TITLE.pattern]
    return sha256(code + rules + json_bytes(constants) + UNIT_KEY.read_bytes() + offerings_hash.encode()).hexdigest()


def paired_paths(source, graduate, duplicate):
    parent = source.parent
    if graduate and parent.name.casefold() != "grad":
        parent /= "grad"
    stem = source.name if duplicate else source.stem
    return {"json": Path("json") / parent / (stem + ".json"),
            "markdown": Path("markdown") / parent / (stem + ".md")}


def save_pair(output, paths, doc, previous, version=None):
    content = {"json": json_bytes(doc), "markdown": markdown(doc)}
    hashes = {kind: sha256(data).hexdigest() for kind, data in content.items()}
    if version and previous.keys() == paths.keys() and all(
        previous[kind]["sha256"] == fingerprint and (output / previous[kind]["path"]).is_file()
        and digest(output / previous[kind]["path"]) == fingerprint for kind, fingerprint in hashes.items()
    ):
        return previous
    if version and (previous or any((output / leaf).exists() for leaf in paths.values())):
        paths = {kind: leaf.with_stem(f"{leaf.stem}_{version}") for kind, leaf in paths.items()}
    for kind, leaf in paths.items():
        path = output / leaf
        if path.is_symlink() or any(parent.is_symlink() for parent in path.parents if parent.is_relative_to(output)):
            raise ValueError(f"Output path includes a symbolic link: {path}")
        if path.exists() and version:
            if digest(path) != hashes[kind]:
                raise FileExistsError(f"Versioned copy already exists with different content: {path}")
        elif path.exists():
            actual = digest(path)
            owned = previous.get(kind, {})
            if actual != hashes[kind] and (
                owned.get("path") != leaf.as_posix() or owned.get("sha256") != actual
            ):
                raise ValueError(f"Existing output has local changes or belongs to another source: {path}")
    for kind, leaf in paths.items():
        path = output / leaf
        if not version or not path.exists():
            save(path, content[kind], preserve=bool(version))
    for kind, old in ({} if version else previous).items():
        leaf = Path(old["path"])
        if leaf != paths.get(kind) and leaf.parts and leaf.parts[0] in {"json", "markdown"} and ".." not in leaf.parts:
            former = output / leaf
            if former.is_file() and not former.is_symlink() and digest(former) == old["sha256"]:
                former.unlink()
    return {kind: {"path": leaf.as_posix(), "sha256": hashes[kind]}
            for kind, leaf in paths.items()}


def choose_sources(candidates, intake, prior, directory, verified_members):
    identities = {}
    reused = 0
    for path in candidates:
        verified = verified_members.get(path)
        if verified and file_stamp(path) == verified[1]:
            identities[path] = verified
            reused += 1
        else:
            identity = fingerprint_source(path)
            if verified and identity[0] != verified[0]:
                raise OSError(f"Archive member changed after verification: {path.relative_to(intake)}")
            identities[path] = identity
    fingerprints = {path: identity[0] for path, identity in identities.items()}
    groups = defaultdict(list)
    for path, fingerprint in fingerprints.items():
        groups[fingerprint].append(path)
    selected = set()
    for fingerprint, copies in groups.items():
        if len(copies) == 1:
            selected.add(copies[0])
            continue
        known = [path for path in copies if prior.get(path.relative_to(intake).as_posix(), {})
                 .get("source", {}).get("sha256") == fingerprint]

        def preference(path):
            source = path.relative_to(intake)
            old = prior.get(source.as_posix(), {})
            courses = old.get("metadata", {}).get("Course") or directory.codes(path.stem)
            if isinstance(courses, str):
                courses = [courses]
            subjects = {course.rsplit(" ", 1)[0] for course in courses}
            subjects.update(row["Owning Unit"] for course in courses for row in directory.rows.get(course, [])
                            if row["Owning Unit"])
            parent = source.parent.as_posix()
            matching_folder = any(re.search(rf"(?<![A-Za-z0-9]){re.escape(subject)}(?![A-Za-z0-9])", parent, re.I)
                                  for subject in subjects)
            regents = old.get("syllabus_type") == "board_of_regents" or bool(REGENTS_LABEL.search(source.as_posix()))
            return (not regents, not (len(known) == 1 and path in known), not matching_folder,
                    FORMATS[source_format(path)], spelling(source), source.as_posix())

        selected.add(min(copies, key=preference))
    return [path for path in candidates if path in selected], identities, reused


def retire_duplicate_pair(output, item, keeper):
    retained = {loc["path"] for loc in keeper["outputs"].values()}
    removable = []
    for kind, location in item["outputs"].items():
        relative = Path(location["path"])
        if relative.is_absolute() or not relative.parts or relative.parts[0] != kind or ".." in relative.parts:
            raise ValueError(f"Unexpected duplicate artifact path: {relative}")
        if location["path"] in retained:
            continue
        path = output / relative
        if path.is_symlink() or any(parent.is_symlink() for parent in path.parents if parent.is_relative_to(output)):
            raise ValueError(f"Duplicate artifact path includes a symbolic link: {relative}")
        if path.exists():
            if not path.is_file() or digest(path) != location["sha256"]:
                raise ValueError(f"Duplicate artifact has local changes: {relative}")
            removable.append(path)
    for path in removable:
        path.unlink()


def source_format(path):
    if path.suffix:
        return path.suffix.lower()
    try:
        with ZipFile(path) as package:
            if {"[Content_Types].xml", "word/document.xml"} <= set(package.namelist()):
                return ".docx"
    except BadZipFile:
        pass
    return ""


def inventory(paths, intake, archive_results):
    zip_paths = {entry["path"] for entry in archive_results}
    for path in paths:
        rel = path.relative_to(intake).as_posix()
        suffix = path.suffix.lower()
        if path.is_symlink() or not path.is_file():
            status = "unresolved"
        elif rel in zip_paths:
            status = "archive"
        elif path.name.startswith((".", "~$")) or "__MACOSX" in path.parts:
            status = "system"
        elif (suffix := source_format(path)) in FORMATS:
            status = "syllabus"
        elif len(Path(rel).parts) == 1 and OFFERINGS_NAME.search(path.name):
            status = "course_offerings"
        elif suffix in EXCLUDED:
            status = "excluded"
        else:
            status = "unsupported"
        yield {"path": rel, "status": status, "format": suffix}


def run(args):
    path = args.intake
    if not path.exists() and path.name in {"intake-26Fall", "intake-26F"}:
        path = path.with_name("intake-26Fall" if path.name == "intake-26F" else "intake-26F")
    intake = path.resolve(strict=True)
    if not intake.is_dir():
        raise ValueError("Task 2 requires a semester intake folder.")
    code, semester = semester_code(intake, args.semester)
    workbook = args.course_directory.resolve() if args.course_directory else latest_course_directory(ROOT, semester)
    offerings = find_offerings(intake)
    offerings_hash, snapshot = offerings_snapshot(offerings)
    course_directory = CourseDirectory(workbook, semester, offerings, snapshot=snapshot)
    output = ROOT / f"cannonical{code}"
    work = ROOT / "work" / "syllabus-extraction" / code
    baseline = ROOT / "reports" / f"syllabus-extraction-{code}.json"
    report = baseline.with_stem(f"{baseline.stem}_{args.version}") if args.version else baseline
    previous_report = args.previous_manifest or baseline
    decisions = json.loads(DECISIONS.read_bytes())
    matching_recipe = matching_signature(offerings_hash)
    reader = Path(__file__).with_name("syllabus_formats.py").read_bytes()
    section_schema = ("".join(inspect.getsource(function) for function in (body_text, document_sections)).encode()
                      + Path(__file__).with_name("table_headings.py").read_bytes())
    extraction_recipe = sha256(reader + section_schema + (ROOT / "requirements.txt").read_bytes()).hexdigest()
    with run_lock(work):
        if args.version and (report.exists() or (report.parent / "archive" / code / "runs" / report.name).exists()):
            raise FileExistsError(f"Versioned manifest already exists: {report}")
        previous = json.loads(previous_report.read_bytes()) if previous_report.is_file() else {}
        if args.previous_manifest and (previous.get("semester") != code or previous.get("intake") != str(intake)
                                       or previous.get("output") != str(output)):
            raise ValueError("The previous manifest must describe this semester, intake, and canonical folder.")
        journal = work / "archives.json"
        started = perf_counter()
        if args.metadata_only:
            log, archives, verified_members = (json.loads(journal.read_bytes()) if journal.is_file() else {}), [], {}
        else:
            log, archives, verified_members = expand_archives(intake, work, journal, args.clean_intake)
        timings = {"archive": round(perf_counter() - started, 3)}
        origins = archive_origins(log)
        directories, paths = tree(intake)
        entries = list(inventory(paths, intake, archives))
        prior = {item["source"]["path"]: item for item in previous.get("documents", [])}
        source_files = sorted((intake / item["path"] for item in entries if item["status"] == "syllabus"),
                              key=lambda candidate: (FORMATS[source_format(candidate)], spelling(candidate)))
        if not source_files:
            raise ValueError("No supported syllabi found in the semester intake.")
        candidates, identities, reused_hashes = choose_sources(source_files, intake, prior, course_directory,
                                                             verified_members)
        duplicates = {path.relative_to(intake).as_posix() for path in identities.keys() - set(candidates)}
        entries = [entry for entry in entries if entry["path"] not in duplicates]
        stem_counts = Counter(spelling(path.relative_to(intake).with_suffix("")) for path in candidates)
        documents = []
        assigned = set()
        actions = Counter()
        for kind in sorted({source_format(path) for path in candidates}, key=FORMATS.get):
            started = perf_counter()
            batch = [path for path in candidates if source_format(path) == kind]
            print(f"{kind}: {len(batch)} files", flush=True)
            def process(path):
                source = path.relative_to(intake)
                rel = source.as_posix()
                old = prior.get(rel, {})
                fingerprint, stamp = identities[path]
                try:
                    if file_stamp(path) != stamp and fingerprint_source(path)[0] != fingerprint:
                        raise OSError("Source changed after duplicate detection.")
                    original = old.get("source", {})
                    same_bytes = original.get("sha256") == fingerprint
                    origin = origins.get(rel, {})
                    identity = {"path": rel, "filename": path.name, "format": kind, "sha256": fingerprint,
                                "box_reference": original.get("box_reference") if same_bytes else None}
                    if same_bytes:
                        identity = original | identity
                    if origin.get("archive_member_sha256") == fingerprint:
                        identity.update(origin)
                    decision = decisions.get(fingerprint)
                    if decision and decision.get("coverage_only_semester", semester) != semester:
                        decision = None
                    match_key = sha256(json_bytes([matching_recipe, identity, decision])).hexdigest()
                    extract_key = sha256(json_bytes([extraction_recipe, kind, fingerprint])).hexdigest()
                    legacy_key = sha256(json_bytes([LEGACY_TEXT_RECIPE, LEGACY_PDF_RECIPE if kind == ".pdf" else None,
                                                     kind, fingerprint])).hexdigest()
                    keys = {"match_key": match_key, "extract_key": extract_key}
                    verified = reuse_pair(output, old, same_bytes)
                    if args.metadata_only and not verified:
                        raise ValueError("Metadata-only pass requires an unchanged source and verified Markdown–JSON pair.")
                    extraction_current = old.get("extract_key", extract_key) in {extract_key, legacy_key}
                    retry_conversion = "word_conversion_failed" in old.get("review_flags", []) and not args.metadata_only
                    if verified and not args.refresh and not retry_conversion and (extraction_current or args.metadata_only):
                        if not extraction_current:
                            keys["extract_key"] = old["extract_key"]
                        if old.get("match_key") == match_key:
                            return {key: value for key, value in (old | {"status": "already_present"}).items()
                                    if key != "reason"}, None, "reused"
                        doc = reuse_metadata(output, old, source, course_directory, path, decision,
                                             seed_key=extract_key if old.get("extract_key") != extract_key else None)
                        doc["source"] = identity
                        return old | keys, doc, "rematched"
                    doc, action = extract_file(path, source, course_directory, identity, decision, extract_key,
                                               legacy_key, args.refresh)
                    return old | keys, doc, action
                except Exception as error:
                    failed = old | {"source": old.get("source", {"path": rel, "sha256": fingerprint}),
                                    "status": "unresolved", "reason": f"{type(error).__name__}: {error}",
                                    "outputs": old.get("outputs", {})}
                    return failed, None, "unresolved"

            with ThreadPoolExecutor(max_workers=args.jobs) as pool:
                for path, (item, doc, action) in zip(batch, pool.map(process, batch), strict=True):
                    actions[action] += 1
                    if doc is None:
                        assigned.update(spelling(Path(artifact["path"])) for artifact in item.get("outputs", {}).values())
                        documents.append(item)
                        continue
                    relative = path.relative_to(intake)
                    options = [stem_counts[spelling(relative.with_suffix(""))] > 1, True]
                    try:
                        for duplicate in dict.fromkeys(options):
                            paths = paired_paths(relative, doc["academic_level"] == "graduate", duplicate)
                            if not any(spelling(leaf) in assigned for leaf in paths.values()):
                                break
                        else:
                            raise ValueError("Two sources resolve to the same output filename.")
                        outputs = save_pair(output, paths, doc, item.get("outputs", {}), args.version)
                        assigned.update(spelling(Path(artifact["path"])) for artifact in outputs.values())
                        documents.append({"source": doc["source"], "status": "saved", "outputs": outputs,
                                          "match_key": item["match_key"], "extract_key": item["extract_key"],
                                          "academic_level": doc["academic_level"], "metadata": doc["metadata"],
                                          "syllabus_type": doc["syllabus_type"],
                                          "include_in_statistics": doc["include_in_statistics"],
                                          "metadata_issues": doc["metadata_evidence"]["issues"],
                                          "review_flags": doc["review_flags"]})
                    except Exception as error:
                        documents.append({"source": item.get("source", doc["source"]), "status": "unresolved",
                                          "reason": str(error), "outputs": item.get("outputs", {})})
            timings[kind] = round(perf_counter() - started, 3)

        discovered = {doc["source"]["path"] for doc in documents}
        keepers = {doc["source"]["sha256"]: doc for doc in documents if doc["status"] != "unresolved"}
        pending = {item["source"]["path"]: item for item in previous.get("pending_duplicate_cleanup", [])}
        withdrawn = []
        for rel, item in prior.items():
            if rel in duplicates or (rel not in discovered and item["source"].get("sha256") in keepers):
                pending[rel] = item
            elif rel not in discovered:
                decision = decisions.get(item["source"].get("sha256"), {})
                if decision.get("exclude_from_semester") == semester:
                    withdrawn.append({"source": item["source"], "reason": decision["reason"],
                                      "outputs": item.get("outputs", {})})
                    continue
                documents.append(item | {"status": "unresolved", "reason": "Source is absent; prior outputs retained."})
        cleanup = []
        for item in pending.values():
            keeper = keepers.get(item["source"].get("sha256"))
            if not keeper:
                cleanup.append(item | {"cleanup_reason": "No verified canonical pair for this digest."})
                continue
            try:
                if not args.version:
                    retire_duplicate_pair(output, item, keeper)
            except (OSError, ValueError) as error:
                cleanup.append(item | {"cleanup_reason": str(error)})
        archived_entries = {entry["path"]: entry for entry in previous.get("inventory", [])
                            if entry["status"] == "archived_excluded"}
        archived_entries.update({entry["path"]: entry for entry in entries})
        all_archives = {item["path"]: item for item in previous.get("archives", [])}
        all_archives.update({item["path"]: item for item in archives})
        statistical_documents = [doc for doc in documents if doc["status"] != "unresolved"
                                 and doc["include_in_statistics"]]
        summary = {"documents": dict(Counter(doc["status"] for doc in documents)),
                   "processing": dict(actions),
                   "archive_member_hashes_reused": reused_hashes,
                   "elapsed_seconds": timings,
                   "duplicate_intake_copies_omitted": len(duplicates),
                   "academic_levels": dict(Counter(doc["academic_level"] for doc in statistical_documents)),
                   "inventory": dict(Counter(entry["status"] for entry in archived_entries.values())),
                   "metadata_review": sum(bool(doc["metadata_issues"]) for doc in statistical_documents),
                   "metadata_issues": dict(Counter(issue for doc in statistical_documents for issue in doc["metadata_issues"])),
                   "flags": dict(Counter(flag for doc in statistical_documents for flag in doc["review_flags"]))}
        manifest = {"schema_version": 1, "timestamp": datetime.now(timezone.utc).isoformat(), "semester": code,
                    "intake": str(intake), "course_directory": str(workbook), "output": str(output),
                    "course_offerings": str(offerings), "course_offerings_sha256": offerings_hash,
                    "roster_concordance": course_directory.concordance,
                    "directories": directories, "inventory": list(archived_entries.values()),
                    "archives": list(all_archives.values()), "summary": summary, "documents": documents,
                    "pending_duplicate_cleanup": cleanup, "withdrawn_sources": withdrawn}
        if digest(offerings) != offerings_hash:
            raise OSError("Workday Course Offerings changed during extraction.")
        save(report, json_bytes(manifest), preserve=bool(args.version))
        print(json.dumps(summary, indent=2))
        print(f"Report: {report}")
        return int(bool(cleanup or summary["documents"].get("unresolved") or summary["inventory"].get("unresolved")
                        or any(item["status"] == "unresolved" for item in all_archives.values())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("intake", type=Path)
    parser.add_argument("--semester", help="Override the semester inferred from the intake folder name.")
    parser.add_argument("--course-directory", type=Path, help="Path to the semester's Task 1 workbook.")
    parser.add_argument("--version", help="Add this timestamp to changed pairs and the new run manifest.")
    parser.add_argument("--previous-manifest", type=Path, help="Read prior verified pairs from this manifest.")
    parser.add_argument("--clean-intake", action="store_true",
                        help="Discard ZIP archives after verified unpacking.")
    rerun = parser.add_mutually_exclusive_group()
    rerun.add_argument("--refresh", action="store_true", help="Re-extract previously verified pairs.")
    rerun.add_argument("--metadata-only", action="store_true", help="Update metadata from verified source-located text.")
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    if args.version and not re.fullmatch(r"[a-z]{3}-\d{2}-\d{2}_(?:[1-9]|1[0-2])-[0-5]\d[ap]m", args.version):
        parser.error("Use a version such as dec-14-26_3-30pm.")
    if args.previous_manifest and not args.previous_manifest.is_file():
        parser.error("The previous manifest does not exist.")
    if not 1 <= args.jobs <= 8:
        parser.error("--jobs must be between 1 and 8.")
    if args.metadata_only and args.clean_intake:
        parser.error("--metadata-only cannot be used with --clean-intake.")
    try:
        return run(args)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Task 2: {error}\n")


if __name__ == "__main__":
    sys.exit(main())
