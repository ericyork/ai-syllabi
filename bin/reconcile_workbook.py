"""Add verified coverage status to each offering category."""

from copy import deepcopy
from functools import cache
from io import BytesIO
import posixpath
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from course_offerings import INTAKE_TABS, lecture_format, section_tab
from syllabus_metadata import HEADERS, normalize_section
from xlsx_layout import set_unit_column_width
from xlsx_rows import REL_ID, SHEET, workbook_rows


NS = SHEET[1:-1]
ET.register_namespace("", NS)
DATA_COLUMNS = "BCDEFGHIJKL"
COURSES_TAB = "Courses"
COVERAGE_TABS = (COURSES_TAB, *INTAKE_TABS[1:])
CANCELLED_TAB = "Cancelled"
OUTSIDE_TAB = "OutsideLAS"
OFF_ROSTER_TABS = (CANCELLED_TAB, OUTSIDE_TAB)


def tag(name):
    return SHEET + name


def add(parent, kind, **attributes):
    return ET.SubElement(parent, tag(kind), attributes)


def inline(parent, address, value, style):
    entry = add(parent, "c", r=address, s=str(style), t="inlineStr")
    add(add(entry, "is"), "t").text = value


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


def lecture_course_codes(tabs):
    return {row["C"] for rows in tabs for row in rows[1:] if row.get("C") and lecture_format(row["G"])}


def coverage_status(content):
    with ZipFile(BytesIO(content)) as workbook:
        book = ET.fromstring(workbook.read("xl/workbook.xml"))
    status = {}
    names = tuple(info.get("name") for info in book.find(tag("sheets")))
    if names != COVERAGE_TABS + tuple(name for name in OFF_ROSTER_TABS if name in names):
        raise ValueError("Unexpected workbook tabs or tab order.")
    tabs = list(workbook_rows(content))[:len(COVERAGE_TABS)]
    lecture_courses = lecture_course_codes(tabs)
    for name, category, rows in zip(COVERAGE_TABS, INTAKE_TABS, tabs, strict=True):
        if not rows or rows[0].get("M") != "Copied?":
            raise ValueError(f"Missing coverage heading on {name}.")
        for row in rows[1:]:
            if not row.get("C"):
                continue
            key = row["C"], normalize_section(row["D"])
            if (section_tab(key[0], row["G"], row["I"], lecture_courses) != category or key in status
                    or row.get("M") not in {"Yes", "No"}):
                raise ValueError(f"Invalid coverage row on {name}: {key}")
            status[key] = row["M"]
    return status


def verify_off_roster(content, cancelled, outside_las):
    with ZipFile(BytesIO(content)) as workbook:
        book = ET.fromstring(workbook.read("xl/workbook.xml"))
    names = tuple(info.get("name") for info in book.find(tag("sheets")))
    tabs = dict(zip(names, workbook_rows(content, collapse_whitespace=False), strict=True))
    for name, records in zip(OFF_ROSTER_TABS, (cancelled, outside_las), strict=True):
        if not records and name not in tabs:
            continue
        rows = tabs.get(name)
        if not rows or rows[0].get("M") != "Copied?":
            raise ValueError(f"Missing worksheet or coverage heading on {name}.")
        expected = sorted(tuple(str(row[field]) for field in HEADERS) + ("Yes",) for row in records)
        actual = sorted(tuple(row.get(column, "") for column in DATA_COLUMNS + "M")
                        for row in rows[1:] if row.get("C"))
        if actual != expected:
            raise ValueError(f"{name} section details failed read-back verification.")


def sheet_part(info, relationships):
    uri = relationships[info.get(REL_ID)]
    return uri.lstrip("/") if uri.startswith("/") else posixpath.normpath("xl/" + uri)


def offering_records(archive, raw, sheets, relationships):
    records = {}
    seen = set()
    tabs = list(workbook_rows(raw, collapse_whitespace=False))
    lecture_courses = lecture_course_codes(tabs)
    for info, values in zip(sheets, tabs, strict=True):
        category = info.get("name")
        sheet = ET.fromstring(archive.read(sheet_part(info, relationships)))
        sheet_rows = sheet.find(tag("sheetData"))
        labels = tuple(values[0].get(column) for column in DATA_COLUMNS)
        if labels[-1] != "Enrolled" or labels[1:3] != ("Course", "Section"):
            raise ValueError("Expected the processed Task 1 Intake layout in columns B–L.")
        tab_records = {}
        for cells, row in zip(sheet_rows[1:], values[1:], strict=True):
            if not row.get("C"):
                continue
            if any(cell.find(tag("f")) is not None for cell in cells):
                raise ValueError("A staged offerings row contains a formula.")
            if section_tab(row["C"], row["G"], row["I"], lecture_courses) != category:
                raise ValueError(f"{row['C']}-{row['D']} is on the wrong intake tab. Regenerate Task 1 Intake.")
            key = row["C"], normalize_section(row["D"])
            if key in seen:
                raise ValueError(f"Duplicate section in processed offerings: {key}")
            seen.add(key)
            tab_records[key] = row["B"], cells
        records[category] = tab_records, sheet_rows[0], sheet.find(tag("cols"))
    return records, seen


def reconcile_sheet(styles_data, records, header, col_specs, confirmed, *, active=False, enrollment_style=None):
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
    def cell_style(original, fill, left, right, top, bottom, *, right_align=False, bold_enrollment=False):
        xf = deepcopy(xfs[original])
        xf.set("fillId", str(fill))
        xf.set("borderId", str(border_id(left, right, top, bottom)))
        xf.set("applyBorder", "1")
        if bold_enrollment:
            xf.set("fontId", xfs[enrollment_style].get("fontId", "0"))
            xf.set("applyFont", "1")
        if right_align:
            alignment = xf.find(tag("alignment"))
            if alignment is None:
                alignment = ET.Element(tag("alignment"))
                xf.insert(0, alignment)
            alignment.set("horizontal", "right")
            xf.set("applyAlignment", "1")
        xfs.append(xf)
        return len(xfs) - 1

    fills = {}
    for index, fill in enumerate(styles.find(tag("fills"))):
        color = fill.find(f".//{tag('fgColor')}")
        if color is not None:
            fills[color.get("rgb")] = index
    stripe_fills = (fills["FFFFFFFF"], fills["FFF2F2F2"])
    gray = fills["FF808080"]

    sheet = ET.Element(tag("worksheet"))
    dimension = add(sheet, "dimension", ref="B1:M1")
    view = add(add(sheet, "sheetViews"), "sheetView", workbookViewId="0",
               **({"tabSelected": "1"} if active else {}))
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
                                         left if column == "B" else None, None, top, bottom,
                                         bold_enrollment=column == "L" and number != 1 and enrollment_style is not None)))
            row.append(copy)
            if column == "L":
                inline(row, f"M{number}", copied,
                       cell_style(int(cell.get("s", "0")), fill, None, right_edge, top, bottom, right_align=True))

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
    conditional = add(sheet, "conditionalFormatting", sqref=f"M2:M{last_row}") if records else None
    for priority, (value, text, fill) in enumerate(
        (("Yes", "FF006100", "FFC6EFCE"), ("No", "FF9C0006", "FFFFC7CE")) if records else (), 1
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
    content = ET.tostring(sheet, encoding="utf-8", xml_declaration=True)
    return set_unit_column_width(content), styles_data, last_row


def off_roster_records(rows, template):
    styles = {re.match(r"[A-Z]+", cell.get("r"))[0]: cell.get("s", "0") for cell in template}
    records = {}
    for row in rows:
        cells = ET.Element(tag("row"))
        for column, field in zip(DATA_COLUMNS, HEADERS, strict=True):
            if field == "Enrolled":
                cell = add(cells, "c", r=f"{column}2", s=styles.get(column, "0"))
                if row[field] != "":
                    add(cell, "v").text = str(row[field])
            else:
                inline(cells, f"{column}2", str(row[field]), styles.get(column, "0"))
        records[(row["Course"], normalize_section(row["Section"]))] = row["Owning Unit"], cells
    return records, int(styles["C"])


def build_workbook(processed, confirmed, cancelled=(), outside_las=()):
    confirmed = set(confirmed)
    raw = processed.read_bytes()
    result = BytesIO()
    with ZipFile(BytesIO(raw)) as source, ZipFile(result, "w") as target:
        book_xml = source.read("xl/workbook.xml")
        book = ET.fromstring(book_xml)
        rels = {rel.get("Id"): rel.get("Target")
                for rel in ET.fromstring(source.read("xl/_rels/workbook.xml.rels"))}
        sheets = book.find(tag("sheets"))
        if tuple(node.get("name") for node in sheets) != INTAKE_TABS:
            raise ValueError("Use the original Task 1 processed workbook as the input.")
        records, roster = offering_records(source, raw, sheets, rels)
        if not confirmed <= roster:
            raise ValueError("Some verified Workday matches are absent from the processed offerings workbook.")

        replacements = {}
        styles = source.read("xl/styles.xml")
        last_rows = []
        string_delta = 0
        for index, info in enumerate(sheets):
            part = sheet_part(info, rels)
            tab_rows, header, columns = records[info.get("name")]
            data, styles, last_row = reconcile_sheet(styles, tab_rows, header, columns, confirmed, active=index == 0)
            replacements[part] = data
            last_rows.append(last_row)
            string_delta += sum(cell.get("t") == "s" for cell in ET.fromstring(data).iter(tag("c")))
            string_delta -= sum(cell.get("t") == "s" for cell in ET.fromstring(source.read(part)).iter(tag("c")))

        book_xml = book_xml.replace(b'<sheet name="Undergraduate"', f'<sheet name="{COURSES_TAB}"'.encode(), 1)
        book_xml = re.sub(rb'(activeTab|firstSheet)="\d+"', rb'\1="0"', book_xml)
        filter_name = re.compile(rb'(<definedName name="_xlnm\._FilterDatabase" localSheetId="(\d+)"[^>]*>)[^<]+')
        def update_filter(match):
            index = int(match[2])
            name = COVERAGE_TABS[index]
            quoted = f"'{name}'" if " " in name else name
            return match[1] + f"{quoted}!$B$1:$M${last_rows[index]}".encode()
        book_xml = filter_name.sub(update_filter, book_xml)
        app = source.read("docProps/app.xml").replace(
            b"<vt:lpstr>Undergraduate</vt:lpstr>", f"<vt:lpstr>{COURSES_TAB}</vt:lpstr>".encode(), 1)
        added_sheets = []
        used_keys = set(roster)
        for name, entries in zip(OFF_ROSTER_TABS, (cancelled, outside_las), strict=True):
            if not entries:
                continue
            template = next(cells for tab_rows, _, _ in records.values() for _, cells in tab_rows.values())
            rows, style = off_roster_records(entries, template)
            if len(rows) != len(entries) or used_keys.intersection(rows):
                raise ValueError(f"{name} sections must be unique and outside the Workday roster.")
            used_keys.update(rows)
            _, header, columns = records[INTAKE_TABS[0]]
            data, styles, last_row = reconcile_sheet(styles, rows, header, columns, set(rows),
                                                     enrollment_style=style if name == CANCELLED_TAB else None)
            index = len(sheets) + len(added_sheets)
            sheet_id = max(int(info.get("sheetId")) for info in sheets) + len(added_sheets) + 1
            relation = f"rId{max(int(key[3:]) for key in rels if re.fullmatch(r'rId[0-9]+', key)) + 1}"
            part = f"worksheets/sheet{sheet_id}.xml"
            rels[relation] = part
            added_sheets.append(("xl/" + part, data))
            book_xml = book_xml.replace(b"</sheets>",
                f'<sheet name="{name}" sheetId="{sheet_id}" r:id="{relation}"/></sheets>'.encode(), 1)
            book_xml = book_xml.replace(b"</definedNames>", (
                f'<definedName name="_xlnm._FilterDatabase" localSheetId="{index}" hidden="1">'
                f'{name}!$B$1:$M${last_row}</definedName></definedNames>').encode(), 1)
            rels_name = "xl/_rels/workbook.xml.rels"
            replacements[rels_name] = replacements.get(rels_name, source.read(rels_name)).replace(b"</Relationships>", (
                f'<Relationship Id="{relation}" '
                f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                f'Target="{part}"/></Relationships>').encode(), 1)
            ct = "[Content_Types].xml"
            replacements[ct] = replacements.get(ct, source.read(ct)).replace(b"</Types>", (
                f'<Override PartName="/xl/{part}" '
                'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>'
            ).encode(), 1)
            app = re.sub(rb'(<vt:lpstr>Worksheets</vt:lpstr></vt:variant><vt:variant><vt:i4>)\d+(</vt:i4>)',
                         lambda m: m[1] + str(index + 1).encode() + m[2], app)
            app = re.sub(rb'(<TitlesOfParts><vt:vector size=")(\d+)(" baseType="lpstr">)(.*?)(</vt:vector>)',
                         lambda m: m[1] + str(int(m[2]) + 1).encode() + m[3] + m[4]
                         + f'<vt:lpstr>{name}</vt:lpstr>'.encode() + m[5], app)
            string_delta += sum(cell.get("t") == "s" for cell in ET.fromstring(data).iter(tag("c")))
        strings = source.read("xl/sharedStrings.xml")
        strings = re.sub(rb'\bcount="(\d+)"', lambda m: f'count="{int(m[1]) + string_delta}"'.encode(), strings, count=1)
        replacements.update({"xl/workbook.xml": book_xml, "xl/styles.xml": styles,
                             "docProps/app.xml": app, "xl/sharedStrings.xml": strings})
        for member in source.infolist():
            target.writestr(member, replacements[member.filename] if member.filename in replacements else source.read(member))
        for added_sheet in added_sheets:
            target.writestr(*added_sheet)

    output = result.getvalue()
    output_tabs = list(workbook_rows(output, collapse_whitespace=False))
    for previous, current in zip(workbook_rows(raw, collapse_whitespace=False),
                                 output_tabs[:len(INTAKE_TABS)], strict=True):
        before = [{k: v for k, v in row.items() if k in DATA_COLUMNS} for row in previous if row.get("C")]
        after = [{k: v for k, v in row.items() if k in DATA_COLUMNS} for row in current if row.get("C")]
        if before != after:
            raise ValueError("Original worksheet data failed read-back verification.")
    used = coverage_status(output)
    if used.keys() != roster or {key for key, value in used.items() if value == "Yes"} != confirmed:
        raise ValueError("Workbook coverage status failed read-back verification.")
    verify_off_roster(output, cancelled, outside_las)
    return output, len(used)
