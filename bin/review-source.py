"""Prepare a local source or a disposable review copy."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

from extract import stage_archive_member


def prepare(source, member, pages):
    if not source.is_file():
        raise ValueError(f"Source file is missing: {source}")
    if not member and not pages:
        return {"path": str(source), "pages": []}

    directory = Path(tempfile.mkdtemp(prefix="ai-syllabi-review-"))
    try:
        if member:
            source = stage_archive_member(source, member, directory)
        if source.suffix.lower() != ".pdf" or not pages:
            return {"path": str(source), "pages": []}

        try:
            # Pass each requested page through Poppler without altering the source.
            fragments = []
            for page in pages:
                pattern = directory / "page-%d.pdf"
                subprocess.run(["pdfseparate", "-f", str(page), "-l", str(page),
                                str(source), str(pattern)],
                               check=True, capture_output=True, timeout=30)
                fragments.append(directory / f"page-{page}.pdf")
            page_label = str(pages[0]) if len(pages) == 1 else f"{pages[0]}–{pages[-1]}"
            preview = directory / f"{source.stem} — source pages {page_label}.pdf"
            if len(fragments) == 1:
                fragments[0].rename(preview)
            else:
                subprocess.run(["pdfunite", *map(str, fragments), str(preview)],
                               check=True, capture_output=True, timeout=30)
            return {"path": str(preview), "pages": pages}
        except (OSError, subprocess.SubprocessError):
            return {"path": str(source), "pages": [],
                    "notice": "Could not create the page excerpt. Opened the complete PDF."}
    except Exception:
        shutil.rmtree(directory)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--member")
    parser.add_argument("--pages", type=int, nargs="+", default=[])
    args = parser.parse_args()
    if any(page < 1 for page in args.pages):
        parser.error("PDF page numbers start at 1.")
    try:
        result = prepare(args.source.resolve(), args.member, sorted(set(args.pages)))
    except (ValueError, OSError, RuntimeError, zipfile.BadZipFile) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
