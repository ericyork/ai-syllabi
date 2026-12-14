"""Recover bordered PDF cells while retaining geometry for verification."""

from collections import Counter

EDGE_TOLERANCE = 3
WEEKDAYS = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}


def weekday_header(row, column_count):
    labels = [cell["text"].strip().casefold() for cell in row["cells"]]
    return len(labels) == column_count and len(set(labels) & WEEKDAYS) >= 2


def table_record(table, page, number):
    raw_rows = [list(zip(row.cells, values))
                for row, values in zip(table.rows, table.extract(), strict=True)]
    # Use the most common outer bounds among rows that contain text.
    bounds = Counter((min(box[0] for box, _ in row if box),
                      max(box[2] for box, _ in row if box))
                     for row in raw_rows if any(value and value.strip() for _, value in row))
    if not bounds:
        return None
    (left, right), _ = bounds.most_common(1)[0]
    columns = sorted({x for row in raw_rows for box, _ in row if box
                      for x in (box[0], box[2]) if left <= x <= right})
    rows, excluded = [], []
    for row in raw_rows:
        cells = []
        for box, text in row:
            if box is None:
                continue
            if box[0] < left or box[2] > right:
                excluded.append({"bbox": box, "text": text or ""})
                continue
            start, stop = columns.index(box[0]), columns.index(box[2])
            cells.append({"column": start + 1, "column_span": stop - start,
                          "bbox": box, "text": text or ""})
        if cells:
            rows.append({"cells": cells})
    if not rows or len(columns) < 3:
        return None
    row_edges = sorted({y for row in rows for cell in row["cells"]
                        for y in (cell["bbox"][1], cell["bbox"][3])})
    for row in rows:
        for cell in row["cells"]:
            _, top, _, bottom = cell["bbox"]
            cell["row"] = row_edges.index(top) + 1
            cell["row_span"] = row_edges.index(bottom) - row_edges.index(top)
    record = {"page": page, "table": number, "bbox": (left, row_edges[0], right, row_edges[-1]),
              "column_edges": columns, "rows": rows}
    if weekday_header(rows[0], len(columns) - 1):
        record["header_row"] = 1
    if excluded:
        record["outlying_cells"] = excluded
    return record


def connect_schedule(previous, current, previous_height, current_height):
    before, after = previous["column_edges"], current["column_edges"]
    header = previous.get("header_source")
    if previous.get("header_row"):
        header = {"page": previous["page"], "table": previous["table"], "row": previous["header_row"]}
    if (header and "header_row" not in current
            and previous["bbox"][3] >= 0.8 * previous_height
            and current["bbox"][1] <= 0.2 * current_height
            and len(before) == len(after)
            and all(abs(a - b) <= EDGE_TOLERANCE for a, b in zip(before, after))):
        current["header_source"] = header
        current["continues"] = {"page": previous["page"], "table": previous["table"]}


def pdf_tables(path):
    import pdfplumber

    results = []
    previous = []
    previous_height = None
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            current = []
            # The line-based detector needs two borders in each orientation for a cell.
            # Merging can remove borders but cannot create extra borders.
            try:
                borders = Counter(edge["orientation"] for edge in page.edges)
                if borders["h"] >= 2 and borders["v"] >= 2:
                    for number, table in enumerate(page.find_tables(), 1):
                        record = table_record(table, page.page_number, number)
                        if record is not None:
                            current.append(record)
            finally:
                page.close()
            if previous and current:
                connect_schedule(previous[-1], current[0], previous_height, page.height)
            results.extend(current)
            previous, previous_height = current, page.height
    return results
