"""Locate probable column labels without reconstructing table geometry."""

import re


COLUMN_LABEL = re.compile(
    r"(?:week(?: of|/module)?|dates?|days?|modules?|units?|topics?(?:/concept)?|"
    r"readings?(?:/assignments due)?|readings?\s*&\s*topics?|course materials|"
    r"activities(?:/assessments and due dates)?|assessments?|assignments?|"
    r"deadlines?|due dates?|points?|total points|percentage(?:/points)?|percent(?: of total)?|"
    r"weights?|grades?|course components|tasks?|description|criteria|scores?)", re.I
)
LAYOUT_GAP = re.compile(r" {3,}|\t+")


def simple_label(text):
    return (len(text) <= 60 and len(text.split()) <= 8 and any(char.isalpha() for char in text)
            and not re.match(r"^[\W\d_]", text) and not re.search(r"[.!?]$|https?://", text))


def probable_labels(labels):
    return (len(labels) >= 2 and all(simple_label(text) for text in labels)
            and any(COLUMN_LABEL.fullmatch(text) for text in labels))


def word_heading(part, rows):
    if not rows:
        return None
    header = next((row for row in rows if row["header"]), rows[0])
    labels = [" ".join(cell["text"].split()) for cell in header["cells"] if cell["text"].strip()]
    if not labels or not (header["header"] or (len(rows) > 1 and probable_labels(labels))):
        return None
    start = next((p for row in rows for cell in row["cells"] for p in cell["paragraphs"]), None)
    return {"part": part, "paragraph": start, "headings": labels} if start is not None else None


def layout_headings(text):
    lines = text.splitlines()
    for index, line in enumerate(lines):
        labels = LAYOUT_GAP.split(line.strip())
        if not probable_labels(labels):
            continue
        following = next((row.strip() for row in lines[index + 1:index + 4] if row.strip()), "")
        if len(LAYOUT_GAP.split(following)) >= 2 and not probable_labels(LAYOUT_GAP.split(following)):
            yield index + 1, labels


def ocr_headings(text):
    aligned = list(layout_headings(text))
    if aligned:
        return aligned
    # OCR may emit a raster schedule column by column. Match only complete known labels.
    labels = {}
    for index, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        matches = [match.group() for match in re.finditer(COLUMN_LABEL, line)]
        if matches and " ".join(matches).casefold() == " ".join(line.split()).casefold():
            for label in matches:
                labels.setdefault(label, index)
    if len(labels) >= 3 and any(re.match(r"week|day|date|module", label, re.I) for label in labels):
        return [(min(labels.values()), list(labels))]
    return []


def pdf_headings(blocks):
    for block in blocks:
        for source, rows in (("text", layout_headings(block["text"])),
                             ("ocr", ocr_headings(block.get("ocr", {}).get("text", "")))):
            for line, headings in rows:
                yield {"page": block["page"], "line": line, "source": source, "headings": headings}
