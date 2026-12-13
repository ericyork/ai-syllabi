"""Read worksheet cells from an XLSX workbook."""

from io import BytesIO
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile

SHEET = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def text_content(node):
    return "".join(t.text or "" for t in node.iter(SHEET + "t"))


def workbook_rows(content, *, collapse_whitespace=True):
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
                    values[reference[0]] = " ".join(value.split()) if collapse_whitespace else value.strip()
                rows.append(values)
            yield rows
