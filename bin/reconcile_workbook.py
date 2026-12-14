"""Add a section-by-section reconciliation tab to the processed offerings workbook."""

from copy import deepcopy
from functools import cache
from io import BytesIO
from pathlib import Path
import posixpath
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from syllabus_metadata import normalize_section
from xlsx_rows import REL_ID, SHEET, workbook_rows


NS = SHEET[1:-1]
ET.register_namespace("", NS)
DATA_COLUMNS = "BCDEFGHIJKL"
COVERAGE_COLUMN = "M"


def tag(name):
    return SHEET + name


def add(parent, kind, **attributes):
    return ET.SubElement(parent, tag(kind), attributes)


def inline(parent, address, value, style):
    entry = add(parent, "c", r=address, s=str(style), t="inlineStr")
    add(add(entry, "is"), "t").text = value


def add_part(data, container, addition):
    closing = f"</{container}>".encode()
    if closing in data:
        return data.replace(closing, addition + closing, 1)
    pattern = rb"<" + container.encode() + rb"(?:\s[^>]*?)?\s*/>"
    result, count = re.subn(pattern, b"<" + container.encode() + b">" + addition + closing, data, count=1)
    if count != 1:
        raise ValueError(f"Missing workbook part container {container}.")
    return result


def append_styles(data, node):
    name = node.tag.removeprefix(SHEET)
    addition = b"".join(ET.tostring(child, encoding="utf-8") for child in node)
    serialized = f'<{name} count="{len(node)}">'.encode() + addition + f"</{name}>".encode()
    pattern = rf"<{name}(?:\s[^>]*?)?(?:/>|>.*?</{name}>)".encode()
    data, count = re.subn(pattern, lambda _: serialized, data, count=1, flags=re.S)
    if count != 1:
        raise ValueError(f"Cannot update workbook {name}.")
    return data


def number_order(section):
    return re.sub(r"\d+", lambda token: token[0].zfill(8), section)


def reconcile_sheet(archive, raw, workbook, relationships, confirmed):
    styles_data = archive.read("xl/styles.xml")
    styles = ET.fromstring(styles_data)
    xfs, borders, dxfs = (styles.find(tag(name)) for name in ("cellXfs", "borders", "dxfs"))

    @cache
    def border_id(left, right, top, bottom):
        border = ET.Element(tag("border"))
        for side, color in zip(("left", "right", "top", "bottom"), (left, right, top, bottom)):
            edge = add(border, side, **({"style": "thin"} if color else {}))
            if color:
                add(edge, "color", rgb=color)
        add(border, "diagonal")
        borders.append(border)
        return len(borders) - 1

    @cache
    def cell_style(original, fill, left, right, top, bottom):
        xf = deepcopy(xfs[original])
        xf.set("fillId", str(fill))
        xf.set("borderId", str(border_id(left, right, top, bottom)))
        xf.set("applyBorder", "1")
        xfs.append(xf)
        return len(xfs) - 1

    fills = {}
    for index, fill in enumerate(styles.find(tag("fills"))):
        color = fill.find(f".//{tag('fgColor')}")
        if color is not None:
            fills[color.get("rgb")] = index
    stripe_fills = (fills["FFFFFFFF"], fills["FFF2F2F2"])
    gray = fills["FF808080"]

    records, header, col_specs = {}, None, None
    for info, values in zip(workbook.find(tag("sheets")), workbook_rows(raw, collapse_whitespace=False), strict=True):
        uri = relationships[info.get(REL_ID)]
        part = uri.lstrip("/") if uri.startswith("/") else posixpath.normpath("xl/" + uri)
        sheet = ET.fromstring(archive.read(part))
        sheet_rows = sheet.find(tag("sheetData"))
        if header is None:
            header = sheet_rows[0]
            col_specs = sheet.find(tag("cols"))
            labels = tuple(values[0].get(column) for column in DATA_COLUMNS)
            if labels[-1] != "Enrolled" or labels[1:3] != ("Course", "Section"):
                raise ValueError("Expected the processed Task 1 Intake layout in columns B–L.")
        for cells, row in zip(sheet_rows[1:], values[1:], strict=True):
            if not row.get("C"):
                continue
            if any(cell.find(tag("f")) is not None for cell in cells):
                raise ValueError("A staged offerings row contains a formula.")
            key = row["C"], normalize_section(row["D"])
            if key in records:
                raise ValueError(f"Duplicate section in processed offerings: {key}")
            records[key] = row["B"], cells
    if not set(confirmed) <= records.keys():
        raise ValueError("Some verified Workday matches are absent from the processed offerings workbook.")

    sheet = ET.Element(tag("worksheet"))
    dimension = add(sheet, "dimension", ref="B1:M1")
    view = add(add(sheet, "sheetViews"), "sheetView", workbookViewId="0", tabSelected="1")
    add(view, "pane", xSplit="4", ySplit="1", topLeftCell="E2", activePane="bottomRight", state="frozen")
    add(sheet, "sheetFormatPr", defaultRowHeight="20", customHeight="1")
    columns = add(sheet, "cols")
    columns.extend(deepcopy(col) for col in col_specs if int(col.get("min")) <= 12)
    add(columns, "col", min="13", max="13", width="12", customWidth="1")
    grid = add(sheet, "sheetData")
    course_border, unit_border, right_edge = "FFA9B6C1", "FF404040", "FF000000"

    def write_cells(original, number, fill, copied, top=None, bottom=None, left=None):
        row = add(grid, "row", r=str(number))
        if number == 1:
            row.attrib.update({"ht": "34", "customHeight": "1"})
        for cell in original:
            column = re.match(r"[A-Z]+", cell.get("r"))[0]
            if column not in DATA_COLUMNS:
                continue
            copy = deepcopy(cell)
            copy.set("r", f"{column}{number}")
            copy.set("s", str(cell_style(int(cell.get("s", "0")), fill,
                                         left if column == "B" else None, None, top, bottom)))
            row.append(copy)
            if column == "L":
                inline(row, f"M{number}", copied,
                       cell_style(int(cell.get("s", "0")), fill, None, right_edge, top, bottom))

    write_cells(header, 1, gray, "Copied?")
    ordered = sorted(records, key=lambda key: (records[key][0].casefold(), key[0], number_order(key[1]), key[1]))
    ordered_groups = [(records[key][0], key[0]) for key in ordered]
    row = 2
    stripe = 1

    def horizontal(group, neighbor):
        if neighbor is None or neighbor[0] != group[0]:
            return unit_border
        if neighbor != group:
            return course_border
        return None

    for i, key in enumerate(ordered):
        group = ordered_groups[i]
        previous = ordered_groups[i - 1] if i else None
        following = ordered_groups[i + 1] if i + 1 < len(ordered_groups) else None
        top, bottom = horizontal(group, previous), horizontal(group, following)
        if top:
            stripe = 1 - stripe
        if top == unit_border:
            add(grid, "row", r=str(row), ht="10", customHeight="1")
            row += 1
        write_cells(records[key][1], row, stripe_fills[stripe], "Yes" if key in confirmed else "No",
                    top, bottom, unit_border)
        row += 1

    last_row = row - 1
    dimension.set("ref", f"B1:M{last_row}")
    add(sheet, "autoFilter", ref=f"B1:M{last_row}")
    conditional = add(sheet, "conditionalFormatting", sqref=f"M2:M{last_row}")
    for priority, (value, text, fill) in enumerate(
        (("Yes", "FF006100", "FFC6EFCE"), ("No", "FF9C0006", "FFFFC7CE")), 1
    ):
        dxf = add(dxfs, "dxf")
        add(add(dxf, "font"), "color", rgb=text)
        pattern = add(add(dxf, "fill"), "patternFill")
        add(pattern, "bgColor", rgb=fill)
        rule = add(conditional, "cfRule", type="cellIs", operator="equal",
                   dxfId=str(len(dxfs) - 1), priority=str(priority))
        add(rule, "formula").text = f'"{value}"'
    for group in (borders, xfs, dxfs):
        styles_data = append_styles(styles_data, group)
    return ET.tostring(sheet, encoding="utf-8", xml_declaration=True), styles_data, last_row, len(records)


def build_workbook(processed, confirmed):
    raw = processed.read_bytes()
    result = BytesIO()
    with ZipFile(BytesIO(raw)) as source, ZipFile(result, "w") as target:
        book_xml = source.read("xl/workbook.xml")
        book = ET.fromstring(book_xml)
        rels_path = "xl/_rels/workbook.xml.rels"
        rels_xml = source.read(rels_path)
        rels = {rel.get("Id"): rel.get("Target") for rel in ET.fromstring(rels_xml)}
        sheets = book.find(tag("sheets"))
        if any(sheet.get("name", "").casefold() == "reconcile" for sheet in sheets):
            raise ValueError("Use the original Task 1 processed workbook as the input.")
        sheet_id = max(int(sheet.get("sheetId")) for sheet in sheets) + 1
        relation = f"rId{max(int(key[3:]) for key in rels if key.startswith('rId')) + 1}"
        number = 1
        while f"xl/worksheets/sheet{number}.xml" in source.namelist():
            number += 1
        part = f"worksheets/sheet{number}.xml"
        new_sheet, style_xml, last_row, count = reconcile_sheet(source, raw, book, rels, confirmed)
        book_xml = book_xml.replace(b"<sheets>", f'<sheets><sheet name="reconcile" sheetId="{sheet_id}" r:id="{relation}"/>'.encode(), 1)
        book_xml = re.sub(rb'localSheetId="(\d+)"', lambda m: f'localSheetId="{int(m[1]) + 1}"'.encode(), book_xml)
        book_xml = re.sub(rb'(activeTab|firstSheet)="\d+"', rb'\1="0"', book_xml)
        rels_xml = add_part(rels_xml, "Relationships",
                           (f'<Relationship Id="{relation}" Target="{part}" '
                            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"/>').encode())
        content = add_part(source.read("[Content_Types].xml"), "Types",
                           (f'<Override PartName="/xl/{part}" '
                            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>').encode())
        app = source.read("docProps/app.xml")
        app = re.sub(rb'(<vt:lpstr>Worksheets</vt:lpstr></vt:variant><vt:variant><vt:i4>)\d+(</vt:i4>)',
                     lambda m: m[1] + str(len(sheets) + 1).encode() + m[2], app)
        app = re.sub(rb'(<TitlesOfParts><vt:vector size=")(\d+)(" baseType="lpstr">)',
                     lambda m: m[1] + str(int(m[2]) + 1).encode() + m[3] + b"<vt:lpstr>reconcile</vt:lpstr>", app)
        strings = source.read("xl/sharedStrings.xml")
        added_refs = sum(cell.get("t") == "s" for cell in ET.fromstring(new_sheet).iter(tag("c")))
        strings = re.sub(rb'\bcount="(\d+)"', lambda m: f'count="{int(m[1]) + added_refs}"'.encode(), strings, count=1)
        replacements = {"xl/workbook.xml": book_xml, rels_path: rels_xml,
                        "[Content_Types].xml": content, "xl/styles.xml": style_xml,
                        "docProps/app.xml": app, "xl/sharedStrings.xml": strings}
        sheet_parts = {"xl/" + rels[node.get(REL_ID)] for node in sheets}
        for member in source.infolist():
            blob = replacements.get(member.filename, source.read(member))
            if member.filename in sheet_parts:
                blob = re.sub(rb' tabSelected="1"', b"", blob, count=1)
            target.writestr(member, blob)
        target.writestr("xl/" + part, new_sheet)
    output = result.getvalue()
    added, *prior = workbook_rows(output, collapse_whitespace=False)
    if added[0].get("M") != "Copied?" or prior != list(workbook_rows(raw, collapse_whitespace=False)):
        raise ValueError("Original worksheet data or copied heading failed read-back verification.")
    used = {(row["C"], normalize_section(row["D"])): row.get("M") for row in added[1:] if row.get("C")}
    if len(used) != count or any(value != ("Yes" if key in confirmed else "No") for key, value in used.items()):
        raise ValueError("Reconcile tab failed section and status read-back verification.")
    return output, count
