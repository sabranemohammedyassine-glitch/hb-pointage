"""File renderers for reports: CSV, XLSX and PDF (FR-EXP-01, ADR-20).

- CSV: UTF-8 with BOM and `;` separators (what a French Excel opens directly); the
  metadata comes first as `#` comment lines.
- XLSX (openpyxl): metadata block, bold frozen header, durations as real Excel durations
  (`[h]:mm`) so that they can be summed.
- PDF (reportlab): landscape A4, metadata, table with the header repeated on each page.
"""

import csv
import io
from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

from app.modules.exports.report import Cell, Minutes, Report, hhmm

MEDIA_TYPES = {
    "csv": "text/csv; charset=utf-8",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}


def _text(cell: Cell) -> str:
    if cell is None:
        return ""
    if isinstance(cell, Minutes):
        return hhmm(cell)
    if isinstance(cell, date):
        return cell.strftime("%d/%m/%Y")
    return str(cell)


def to_csv(report: Report) -> bytes:
    buf = io.StringIO()
    buf.write("﻿")
    writer = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    writer.writerow([f"# {report.title}"])
    for label, value in report.meta:
        writer.writerow([f"# {label}", value])
    writer.writerow(report.header)
    for row in report.rows:
        writer.writerow([_text(c) for c in row])
    return buf.getvalue().encode("utf-8")


def to_xlsx(report: Report) -> bytes:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = report.title[:31]
    ws.append([report.title])
    ws["A1"].font = Font(bold=True, size=14)
    for label, value in report.meta:
        ws.append([label, value])
    ws.append([])
    header_row = ws.max_row + 1
    ws.append(report.header)
    for cell in ws[header_row]:
        cell.font = Font(bold=True)
    for row in report.rows:
        ws.append([c / 1440 if isinstance(c, Minutes) else c for c in row])
        for col, item in enumerate(row, start=1):
            if isinstance(item, Minutes):
                ws.cell(ws.max_row, col).number_format = "[h]:mm"
            elif isinstance(item, date):
                ws.cell(ws.max_row, col).number_format = "dd/mm/yyyy"
    ws.freeze_panes = ws.cell(header_row + 1, 3)
    for col, title in enumerate(report.header, start=1):
        ws.column_dimensions[get_column_letter(col)].width = max(10, min(40, len(title) + 2))
    ws.column_dimensions["B"].width = 26
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def to_pdf(report: Report) -> bytes:
    out = io.BytesIO()
    doc = SimpleDocTemplate(
        out,
        pagesize=landscape(A4),
        leftMargin=10 * mm,
        rightMargin=10 * mm,
        topMargin=10 * mm,
        bottomMargin=10 * mm,
        title=report.title,
    )
    styles = getSampleStyleSheet()
    small = styles["Normal"].clone("small", fontSize=7, leading=8.5)
    cell = styles["Normal"].clone("cell", fontSize=6.5, leading=7.5)
    story: list[object] = [Paragraph(report.title, styles["Title"])]
    meta = " · ".join(f"<b>{label}</b> : {value}" for label, value in report.meta)
    story += [Paragraph(meta, small), Spacer(1, 4 * mm)]
    data = [[Paragraph(f"<b>{h}</b>", cell) for h in report.header]]
    data += [[Paragraph(_text(c), cell) for c in row] for row in report.rows]
    if not report.rows:
        data.append(
            [Paragraph("Aucune donnée pour ces filtres.", cell)] + [""] * (len(report.header) - 1)
        )
    table = LongTable(data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef7")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f7f7")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    story.append(table)
    doc.build(story)
    return out.getvalue()


RENDERERS = {"csv": to_csv, "xlsx": to_xlsx, "pdf": to_pdf}
