"""Rotate superseded semester exports after the replacement is verified."""

from datetime import datetime
from os.path import relpath
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.parse import unquote


WORKBOOK_ARCHIVE = "archived-workbooks"
REPORT_ARCHIVE = "archived-reports"
VERSION = r"(?:_[a-z]{3}-\d{2}-\d{2}_\d{1,2}-\d{2}[ap]m)?"


def publication_version():
    now = datetime.now()
    month = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")[now.month - 1]
    return f"{month}-{now:%d-%y}_{now.hour % 12 or 12}-{now:%M}{'am' if now.hour < 12 else 'pm'}"


def generated_files(directory, stem, extension):
    if not directory.is_dir():
        return []
    pattern = re.compile(re.escape(stem) + VERSION + re.escape(extension) + r"\Z")
    return sorted(path for path in directory.iterdir() if pattern.fullmatch(path.name) and path.is_file()
                  and not path.is_symlink())


def archived_workbook(path):
    candidate = path.parent / WORKBOOK_ARCHIVE / path.name
    return candidate if not path.exists() and candidate.is_file() else path


def archive_file(source, destination, *, content=None):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_symlink():
        raise ValueError(f"Archive destination is a symbolic link: {destination}")
    if content is None and not destination.exists():
        destination.hardlink_to(source)
    else:
        expected = source.read_bytes() if content is None else content
        if not destination.exists():
            with NamedTemporaryFile(dir=destination.parent) as staged:
                staged.write(expected)
                staged.flush()
                destination.hardlink_to(Path(staged.name))
        if destination.read_bytes() != expected:
            raise ValueError(f"An archive with different content already exists at {destination}.")
    source.unlink()


def coverage_workbook_link(content, workbook, report):
    link = Path(relpath(workbook, report.parent)).as_posix()
    return re.sub(rb"\[Reconciled workbook\]\(<[^>]+>\)",
                  lambda _: f"[Reconciled workbook](<{link}>)".encode(), content)


def archive_workbooks(current, stem):
    root = current.parent
    if not current.is_file():
        raise ValueError(f"Cannot archive older workbooks before saving {current}.")
    (root / WORKBOOK_ARCHIVE).mkdir(exist_ok=True)
    archived = 0
    for path in generated_files(root, stem, ".xlsx"):
        if path == current:
            continue
        if path.with_name("~$" + path.name).exists():
            print(f"Workbook is still open. Kept {path} for the next archive pass.")
            continue
        destination = root / WORKBOOK_ARCHIVE / path.name
        archive_file(path, destination)
        report = root / REPORT_ARCHIVE / f"courses{path.stem.removeprefix('data')}.md"
        if stem.startswith("data") and report.is_file() and not report.is_symlink():
            content = report.read_bytes()
            updated = coverage_workbook_link(content, destination, report)
            if updated != content:
                with NamedTemporaryFile(dir=report.parent, delete=False) as staged:
                    staged.write(updated)
                temporary = Path(staged.name)
                try:
                    if temporary.read_bytes() != updated:
                        raise OSError(f"Could not verify workbook link for {report}.")
                    temporary.replace(report)
                finally:
                    temporary.unlink(missing_ok=True)
        archived += 1
    return archived


def archive_coverage_reports(current, term, legacy_directory):
    root = current.parent
    if not current.is_file():
        raise ValueError(f"Cannot archive older reports before saving {current}.")
    (root / REPORT_ARCHIVE).mkdir(exist_ok=True)
    stem = f"courses{term}reconciled"
    archived = 0
    for directory in dict.fromkeys((root, legacy_directory)):
        for path in generated_files(directory, stem, ".md"):
            if path == current:
                continue
            destination = root / REPORT_ARCHIVE / path.name
            workbook_name = "data" + path.stem.removeprefix("courses") + ".xlsx"
            workbook = archived_workbook(root / workbook_name)
            if not workbook.exists():
                workbook = root / WORKBOOK_ARCHIVE / workbook_name
            def rebase_source(match):
                target = unquote(match[1].decode())
                relative = Path(target)
                if relative.is_absolute() or "://" in target or target.startswith("#"):
                    return match[0]
                original = path.parent / relative
                if not original.is_file():
                    return match[0]
                updated = Path(relpath(original, destination.parent)).as_posix().replace("<", "%3C").replace(">", "%3E")
                return f"](<{updated}>)".encode()

            content = re.sub(rb"\]\(<([^>]+)>\)", rebase_source, path.read_bytes())
            content = coverage_workbook_link(content, workbook, destination)
            archive_file(path, destination, content=content)
            archived += 1
    return archived
