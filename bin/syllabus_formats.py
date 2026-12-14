"""Recover source-located text, links, and tables from syllabus documents."""

from pathlib import Path, PurePosixPath
from collections import Counter
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile

WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
REL_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
MAX_MEMBER_BYTES = 128 * 1024 * 1024


def heading_level(properties):
    if properties is None:
        return None
    style = properties.find(WORD + "pStyle")
    if style is not None:
        heading = re.fullmatch(r"Heading([1-9])", style.get(WORD + "val", ""), re.I)
        if heading:
            return int(heading[1])
    outline = properties.find(WORD + "outlineLvl")
    if outline is not None and re.fullmatch(r"[0-8]", outline.get(WORD + "val", "")):
        return int(outline.get(WORD + "val")) + 1
    return None


def word_blocks(path):
    blocks = []
    tables = []
    flags = ["verify_word_layout_and_nontext_content"]
    with zipfile.ZipFile(path) as package:
        parts = ["word/document.xml"]
        parts.extend(part for part in ("word/footnotes.xml", "word/endnotes.xml")
                     if part in package.namelist())
        parts.extend(sorted(name for name in package.namelist()
                            if name.startswith(("word/header", "word/footer"))
                            and name.endswith(".xml")))
        for part in parts:
            tree = ET.fromstring(package.read(part))
            part_path = PurePosixPath(part)
            rels_path = str(part_path.parent / "_rels" / (part_path.name + ".rels"))
            relationships = {}
            if rels_path in package.namelist():
                relationships = {relation.get("Id"): relation.get("Target")
                                 for relation in ET.fromstring(package.read(rels_path))
                                 if relation.get("Type", "").endswith("/hyperlink")
                                 and relation.get("TargetMode") == "External"}
            fields = []
            paragraphs = {element: index for index, element in enumerate(tree.iter(WORD + "p"), 1)}
            part_blocks = {}
            for paragraph, index in paragraphs.items():
                text, links = paragraph_content(paragraph, relationships, fields)
                if text.strip() or links:
                    block = {"part": part, "paragraph": index, "text": text, "links": links}
                    properties = paragraph.find(WORD + "pPr")
                    heading = heading_level(properties)
                    if heading and text.strip() and part == "word/document.xml":
                        block["heading_level"] = heading
                    numbering = paragraph.find(f"{WORD}pPr/{WORD}numPr")
                    if numbering is not None:
                        block["list_numbering"] = {node.tag.split("}")[-1]: node.get(WORD + "val")
                                                   for node in numbering}
                    blocks.append(block)
                    part_blocks[index] = block
            for index, table in enumerate(tree.iter(WORD + "tbl"), 1):
                tables.append({"part": part, "table": index,
                               "rows": table_rows(table, paragraphs, part_blocks)})
    if any(link["url"] is None for block in blocks for link in block["links"]):
        flags.append("unresolved_word_link")
    return blocks, flags, tables


def table_rows(table, paragraphs, blocks):
    rows = []
    for row in table.findall(WORD + "tr"):
        properties = row.find(WORD + "trPr")
        header = properties.find(WORD + "tblHeader") if properties is not None else None
        cells = []
        for cell in row.findall(WORD + "tc"):
            ids = [paragraphs[p] for p in cell.findall(WORD + "p") if paragraphs[p] in blocks]
            result = {"paragraphs": ids, "text": "\n".join(blocks[i]["text"] for i in ids)}
            span = cell.find(f"{WORD}tcPr/{WORD}gridSpan")
            merge = cell.find(f"{WORD}tcPr/{WORD}vMerge")
            if span is not None:
                result["column_span"] = int(span.get(WORD + "val", "1"))
            if merge is not None:
                result["vertical_merge"] = merge.get(WORD + "val", "continue")
            cells.append(result)
        rows.append({"header": header is not None and header.get(WORD + "val") not in {"0", "false", "off"},
                     "cells": cells})
    return rows


def field_link(instruction, label):
    command = re.match(r"^\s*HYPERLINK\b\s*(.*)", instruction, re.IGNORECASE | re.DOTALL)
    if not command:
        return None
    arguments = command[1].strip()
    if re.match(r"^\\l(?:\s|$)", arguments, re.IGNORECASE):
        return None  # An intra-document bookmark.
    target = re.match(r'^"([^"]*)"|^([^\s\\"]+)', arguments)
    if not target:
        return {"label": label, "url": None}
    url = target[1] if target[1] is not None else target[2]
    bookmark = re.search(r'(?:^|\s)\\l\s+(?:"([^"]+)"|([^\s\\]+))',
                         arguments[target.end():], re.IGNORECASE)
    if url and bookmark:
        url += "#" + (bookmark[1] or bookmark[2])
    return {"label": label, "url": url or None}


def paragraph_content(paragraph, relationships, fields):
    fragments = []
    links = []
    for field in fields:
        if field["start"] is not None:
            field["start"] = 0

    def finish_field(instruction, start):
        link = field_link(instruction, "".join(fragments[start:]) if start is not None else "")
        if link:
            links.append(link)

    def visit(node):
        if node.tag == WORD + "p":
            # A nested text box paragraph is extracted separately.
            return
        if node.tag == WORD + "fldChar":
            kind = node.get(WORD + "fldCharType")
            if kind == "begin":
                fields.append({"instruction": [], "start": None, "segments": [], "link": None})
            elif fields and kind == "separate":
                fields[-1]["start"] = len(fragments)
            elif fields and kind == "end":
                field = fields.pop()
                if field["start"] is not None:
                    field["segments"].append("".join(fragments[field["start"]:]))
                link = field_link("".join(field["instruction"]), "\n".join(field["segments"]))
                if field["link"] is not None and link:
                    field["link"].update(link)
                elif link:
                    links.append(link)
        elif node.tag == WORD + "instrText":
            if fields and fields[-1]["start"] is None:
                fields[-1]["instruction"].append(node.text or "")
        elif node.tag == WORD + "t":
            fragments.append(node.text or "")
        elif node.tag in {WORD + "tab", WORD + "ptab"}:
            fragments.append("\t")
        elif node.tag in {WORD + "br", WORD + "cr"}:
            fragments.append("\n")
        elif node.tag == WORD + "noBreakHyphen":
            fragments.append("‑")
        else:
            start = len(fragments)
            for child in node:
                visit(child)
            if node.tag == WORD + "hyperlink" and node.get(REL_ID):
                links.append({"label": "".join(fragments[start:]),
                              "url": relationships.get(node.get(REL_ID))})
            elif node.tag == WORD + "fldSimple":
                finish_field(node.get(WORD + "instr", ""), start)

    for child in paragraph:
        visit(child)
    for field in fields:
        if field["start"] is not None:
            field["segments"].append("".join(fragments[field["start"]:]))
        if field["link"] is None and field_link("".join(field["instruction"]), ""):
            field["link"] = {"label": "", "url": None}
            links.append(field["link"])
    return "".join(fragments), links


def command_text(args):
    result = subprocess.run(args, capture_output=True, check=True, timeout=60)
    return result.stdout.decode("utf-8")


def pdf_blocks(path):
    text = command_text(["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"])
    pages = text.removesuffix("\f").split("\f")
    blocks = [{"page": index, "text": page.rstrip("\n"), "links": []}
              for index, page in enumerate(pages, 1)]
    flags = ["verify_pdf_reading_order"]
    if any(not page.strip() for page in pages):
        flags.append("page_without_text_check_for_ocr")
    if any(0 < len(page.split()) < 20 for page in pages):
        flags.append("page_with_sparse_text_check_for_ocr")
    try:
        annotations = command_text(["pdfinfo", "-url", str(path)])
    except (OSError, UnicodeError, subprocess.SubprocessError):
        flags.append("pdf_links_unavailable")
        return blocks, flags
    for line in annotations.splitlines():
        fields = line.split(maxsplit=2)
        if len(fields) == 3 and fields[0].isdecimal():
            page, kind, url = fields
            index = int(page) - 1
            if 0 <= index < len(blocks):
                blocks[index]["links"].append({"kind": kind, "url": url})
    return blocks, flags


def ocr_sparse_pages(path, blocks, flags):
    sparse = [block for block in blocks if len(block["text"].split()) < 20]
    if not sparse:
        return
    if not (shutil.which("pdftoppm") and shutil.which("tesseract")):
        flags.append("ocr_tools_unavailable")
        return
    with tempfile.TemporaryDirectory(prefix="syllabus-ocr-") as directory:
        prefix = Path(directory) / "page"
        for block in sparse:
            page = str(block["page"])
            try:
                command_text(["pdftoppm", "-f", page, "-l", page, "-r", "200", "-png",
                              "-singlefile", str(path), str(prefix)])
                text = command_text(["tesseract", str(prefix.with_suffix(".png")), "stdout", "-l", "eng"]).strip()
                block["ocr"] = {"engine": "Tesseract", "text": text}
                if not text and not block["text"].strip():
                    flags.append(f"no_text_on_page_{page}")
            except (OSError, UnicodeError, subprocess.SubprocessError):
                flags.append(f"ocr_failed_on_page_{page}")


def legacy_visible_text_coverage(path, blocks):
    native = command_text(["textutil", "-convert", "txt", "-stdout", str(path)])
    # textutil emits raw Word field instructions beside the visible link labels.
    visible = re.sub(r'\bHYPERLINK[ \t]+(?:"[^"\r\n]*"|\S+)', "", native, flags=re.I)
    expected = Counter(re.findall(r"\w+", visible.casefold()))
    extracted = Counter(re.findall(r"\w+", "\n".join(block["text"] for block in blocks).casefold()))
    return sum((expected & extracted).values()) / sum(expected.values()) if expected else None


def converted_word_blocks(path):
    converter = shutil.which("soffice")
    mac_converter = Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")
    if not converter and mac_converter.is_file():
        converter = str(mac_converter)
    if not converter and path.suffix.lower() == ".doc":
        text = command_text(["/usr/bin/textutil", "-convert", "txt", "-stdout", str(path)])
        return [{"text": text, "links": []}], ["legacy_word_plain_text_only", "legacy_word_converter_unavailable"], []
    if not converter:
        raise ValueError("LibreOffice is required for this format.")

    with tempfile.TemporaryDirectory(prefix="ai-syllabi-doc-") as staging:
        work = Path(staging)
        # A private profile keeps the conversion separate from interactive sessions.
        # A simple staged filename avoids conversion failures for long or unusual names.
        source = work / ("source" + path.suffix.lower())
        shutil.copyfile(path, source)
        subprocess.run([converter, f"-env:UserInstallation={(work / 'profile').as_uri()}",
                        "--headless", "--convert-to", "docx:Office Open XML Text",
                        "--outdir", str(work), str(source)], capture_output=True, check=True, timeout=90)
        converted = work / "source.docx"
        if not converted.is_file():
            raise ValueError("LibreOffice did not produce a DOCX for this legacy input.")
        blocks, flags, tables = word_blocks(converted)
        if path.suffix.lower() == ".doc" and shutil.which("textutil"):
            try:
                coverage = legacy_visible_text_coverage(path, blocks)
                if coverage is None or coverage < 0.95:
                    flags.append("legacy_text_comparison_needs_review")
            except (OSError, UnicodeError, subprocess.SubprocessError):
                flags.append("legacy_text_comparison_unavailable")
        return blocks, [*flags, "verify_word_conversion"], tables


def extract(path):
    extension = path.suffix.lower()
    if extension in {".docx", ".dotx", ".docm", ".dotm"}:
        return word_blocks(path)
    if extension == ".pdf":
        blocks, flags = pdf_blocks(path)
        ocr_sparse_pages(path, blocks, flags)
        try:
            from pdf_tables import pdf_tables
            tables = pdf_tables(path)
        except ModuleNotFoundError as error:
            if error.name != "pdfplumber":
                raise
            flags.append("pdf_table_detector_unavailable")
            tables = []
        except Exception as error:
            flags.append(f"pdf_table_recovery_failed:{type(error).__name__}")
            tables = []
        if any(table.get("outlying_cells") for table in tables):
            flags.append("pdf_table_outlying_cells_review")
        if any(table.get("continues") for table in tables):
            flags.append("verify_pdf_table_continuation")
        return blocks, flags, tables
    if extension in {".doc", ".dot", ".rtf", ".odt"}:
        try:
            return converted_word_blocks(path)
        except (OSError, UnicodeError, subprocess.SubprocessError, ValueError, zipfile.BadZipFile, ET.ParseError):
            if extension != ".doc" or not shutil.which("textutil"):
                raise
            text = command_text(["textutil", "-convert", "txt", "-stdout", str(path)])
            return [{"text": text, "links": []}], ["legacy_word_plain_text_only", "word_conversion_failed"], []
    raise ValueError(f"Unsupported syllabus format: {extension}")
