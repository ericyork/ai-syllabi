"""Apply workbook layout settings that require an exact Excel width."""

from io import BytesIO
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile


# Saved by Excel on the edited Reconciled tab of the December 15 9:49 a.m. workbook.
UNIT_COLUMN_WIDTH = "13.83203125"


def set_unit_column_width(sheet):
    found = False

    def set_width(match):
        nonlocal found
        attributes = ET.fromstring(match[0]).attrib
        first, last = int(attributes["min"]), int(attributes["max"])
        if not first <= 2 <= last:
            return match[0]
        found = True
        columns = []
        if first < 2:
            columns.append(attributes | {"max": "1"})
        columns.append(attributes | {"min": "2", "max": "2", "width": UNIT_COLUMN_WIDTH, "customWidth": "1"})
        if last > 2:
            columns.append(attributes | {"min": "3"})
        return b"".join(ET.tostring(ET.Element("col", column), encoding="utf-8") for column in columns)

    result = re.sub(rb"<col\s+[^>]+/>", set_width, sheet)
    if not found:
        raise ValueError("The worksheet is missing a Unit column width.")
    return result


def apply_unit_width(workbook):
    output = BytesIO()
    with ZipFile(BytesIO(workbook)) as source, ZipFile(output, "w") as target:
        for member in source.infolist():
            data = source.read(member)
            if re.fullmatch(r"xl/worksheets/sheet[0-9]+\.xml", member.filename):
                data = set_unit_column_width(data)
            target.writestr(member, data)
    return output.getvalue()
