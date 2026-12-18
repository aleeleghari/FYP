"""
Reliable report exporters for smell-analysis results.

Produces valid PDF, Excel (XLSX), and CSV binaries that open in standard apps.
"""

from __future__ import annotations

import csv
from datetime import datetime
from io import BytesIO, StringIO
from typing import Any, Dict, List, Tuple


def _stats(results: Dict[str, Any]) -> Dict[str, Any]:
    tests = results.get("tests") or []
    total = len(tests)
    passed = sum(1 for t in tests if t.get("status") == "PASSED")
    failed = sum(1 for t in tests if t.get("status") == "FAILED")
    error = sum(1 for t in tests if t.get("status") == "ERROR")
    smell_total = sum(len(t.get("smellDetails") or []) for t in tests)
    pass_rate = round((passed / total * 100) if total else 0, 2)
    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "error": error,
        "pass_rate": pass_rate,
        "smell_total": smell_total,
        "execution_time": (results.get("statistics") or {}).get("execution_time", "-"),
    }


_FORMULA_LEAD_CHARS = ("=", "+", "-", "@", "\t", "\r")


def _safe(value: Any) -> str:
    """Sanitize a value for CSV/Excel cells.

    Besides stripping NUL bytes, this neutralizes CSV/Excel formula injection
    (CWE-1236): spec file names and step text come from user-authored .spec
    content, so a step like `* -2+3+cmd|' /C calc'!A0` would otherwise be
    written verbatim and executed as a formula by Excel when the export is
    opened. Prefixing a leading `=`/`+`/`-`/`@`/tab/CR with a single quote is
    the standard mitigation; spreadsheet apps treat the cell as plain text.
    """
    if value is None:
        return ""
    text = str(value).replace("\x00", "")
    if text.startswith(_FORMULA_LEAD_CHARS):
        text = "'" + text
    return text


def build_csv(results: Dict[str, Any]) -> Tuple[BytesIO, str, str]:
    """Return (buffer, mimetype, filename) for CSV export with BOM for Excel."""
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Spec File", "Status", "Smell Count", "Smell Types", "Duration", "Summary"
    ])

    for test in results.get("tests") or []:
        smells = test.get("smellDetails") or []
        types = sorted({s.get("type", "Unknown") for s in smells})
        writer.writerow([
            _safe(test.get("name")),
            _safe(test.get("status")),
            len(smells),
            "; ".join(types),
            _safe(test.get("duration")),
            _safe((test.get("message") or "")[:500]),
        ])

        for smell in smells:
            writer.writerow([
                _safe(test.get("name")),
                "SMELL",
                "",
                _safe(smell.get("type")),
                f"line {smell.get('line', '')}",
                _safe(smell.get("reason")),
            ])

    # UTF-8 BOM so Excel opens Unicode correctly
    data = "\ufeff" + output.getvalue()
    buf = BytesIO(data.encode("utf-8"))
    buf.seek(0)
    return buf, "text/csv; charset=utf-8", "smell-report.csv"


def build_excel(results: Dict[str, Any]) -> Tuple[BytesIO, str, str]:
    """Return a real .xlsx workbook."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    stats = _stats(results)

    # --- Summary sheet ---
    ws = wb.active
    ws.title = "Summary"
    header_fill = PatternFill("solid", fgColor="0F766E")
    header_font = Font(bold=True, color="FFFFFF")
    thin = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )

    ws["A1"] = "Gauge Smell Analysis Report"
    ws["A1"].font = Font(bold=True, size=16, color="0F766E")
    ws["A2"] = f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    ws["A3"] = f"Source timestamp: {_safe(results.get('timestamp'))}"

    summary_rows = [
        ("Total Specs", stats["total"]),
        ("Clean Specs", stats["passed"]),
        ("Specs With Smells", stats["failed"]),
        ("Errors", stats["error"]),
        ("Clean Rate %", stats["pass_rate"]),
        ("Total Smells", stats["smell_total"]),
        ("Analysis Time", stats["execution_time"]),
    ]
    ws["A5"] = "Metric"
    ws["B5"] = "Value"
    for cell in (ws["A5"], ws["B5"]):
        cell.fill = header_fill
        cell.font = header_font
    for i, (label, value) in enumerate(summary_rows, start=6):
        ws[f"A{i}"] = label
        ws[f"B{i}"] = value
        ws[f"A{i}"].border = thin
        ws[f"B{i}"].border = thin

    ws.column_dimensions["A"].width = 28
    ws.column_dimensions["B"].width = 24

    # --- Specs sheet ---
    specs = wb.create_sheet("Specs")
    headers = ["Spec File", "Status", "Smell Count", "Duration", "Message"]
    specs.append(headers)
    for col, _ in enumerate(headers, 1):
        cell = specs.cell(1, col)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")
        cell.border = thin

    # Track the row index manually instead of re-querying `.max_row` per cell:
    # that property is O(rows) in openpyxl, so calling it inside a per-cell
    # loop turns styling into an accidental O(n^2) -- 50s+ for a few thousand
    # rows instead of well under a second.
    specs_row_idx = 1
    for test in results.get("tests") or []:
        smells = test.get("smellDetails") or []
        row = [
            _safe(test.get("name")),
            _safe(test.get("status")),
            len(smells),
            _safe(test.get("duration")),
            _safe((test.get("message") or "")[:1000]),
        ]
        specs.append(row)
        specs_row_idx += 1
        for col in range(1, 6):
            specs.cell(specs_row_idx, col).border = thin

    for idx, width in enumerate([32, 12, 14, 12, 60], start=1):
        specs.column_dimensions[get_column_letter(idx)].width = width

    # --- Smells sheet ---
    smells_ws = wb.create_sheet("Smells")
    smell_headers = ["Spec File", "Line", "Type", "Reason", "Step Detail", "Extra"]
    smells_ws.append(smell_headers)
    for col, _ in enumerate(smell_headers, 1):
        cell = smells_ws.cell(1, col)
        cell.fill = header_fill
        cell.font = header_font
        cell.border = thin

    smells_row_idx = 1
    for test in results.get("tests") or []:
        for smell in test.get("smellDetails") or []:
            extra_bits = []
            for key in ("word", "value", "path", "url", "resource", "keyword"):
                if smell.get(key):
                    extra_bits.append(f"{key}={smell[key]}")
            smells_ws.append([
                _safe(test.get("name")),
                smell.get("line", ""),
                _safe(smell.get("type")),
                _safe(smell.get("reason")),
                _safe(smell.get("detail")),
                _safe("; ".join(extra_bits)),
            ])
            smells_row_idx += 1
            for col in range(1, 7):
                smells_ws.cell(smells_row_idx, col).border = thin

    for idx, width in enumerate([28, 8, 28, 48, 55, 30], start=1):
        smells_ws.column_dimensions[get_column_letter(idx)].width = width

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return (
        buf,
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "smell-report.xlsx",
    )


def build_pdf(results: Dict[str, Any]) -> Tuple[BytesIO, str, str]:
    """Return a real PDF document (never text disguised as PDF)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
        PageBreak,
    )

    stats = _stats(results)
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.7 * inch,
        rightMargin=0.7 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch,
        title="Gauge Smell Analysis Report",
        author="Gauge Smell Detector",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=20,
        textColor=colors.HexColor("#0F766E"),
        spaceAfter=12,
    )
    h2 = ParagraphStyle(
        "ReportH2",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#134E4A"),
        spaceBefore=12,
        spaceAfter=8,
    )
    body = ParagraphStyle(
        "ReportBody",
        parent=styles["Normal"],
        fontSize=9,
        leading=12,
    )
    small = ParagraphStyle(
        "ReportSmall",
        parent=styles["Normal"],
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#475569"),
    )

    elements: List[Any] = []
    elements.append(Paragraph("Gauge Smell Analysis Report", title_style))
    elements.append(Paragraph(
        f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} · "
        f"Source { _safe(results.get('timestamp')) }",
        small,
    ))
    elements.append(Spacer(1, 0.2 * inch))

    elements.append(Paragraph("Overview", h2))
    overview = [
        ["Metric", "Value"],
        ["Total Specs", str(stats["total"])],
        ["Clean Specs", str(stats["passed"])],
        ["Specs With Smells", str(stats["failed"])],
        ["Errors", str(stats["error"])],
        ["Clean Rate", f"{stats['pass_rate']}%"],
        ["Total Smells", str(stats["smell_total"])],
    ]
    overview_table = Table(overview, colWidths=[2.5 * inch, 2.0 * inch])
    overview_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F766E")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F8FAFC")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#F8FAFC"), colors.white]),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.append(overview_table)

    elements.append(Paragraph("Spec Results", h2))
    spec_rows = [["Spec File", "Status", "Smells"]]
    for test in results.get("tests") or []:
        smell_count = len(test.get("smellDetails") or [])
        name = _safe(test.get("name"))
        # Escape XML special chars for Paragraph
        name_para = Paragraph(name.replace("&", "&amp;").replace("<", "&lt;"), body)
        spec_rows.append([
            name_para,
            _safe(test.get("status")),
            str(smell_count),
        ])

    spec_table = Table(spec_rows, colWidths=[4.2 * inch, 1.1 * inch, 0.9 * inch])
    spec_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#134E4A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    elements.append(spec_table)

    # Smell details (cap to keep PDF reasonable)
    smell_rows = [["Spec", "Line", "Type", "Reason"]]
    smell_limit = 80
    added = 0
    for test in results.get("tests") or []:
        for smell in test.get("smellDetails") or []:
            if added >= smell_limit:
                break
            smell_rows.append([
                Paragraph(_safe(test.get("name")).replace("&", "&amp;").replace("<", "&lt;"), small),
                str(smell.get("line", "")),
                Paragraph(_safe(smell.get("type")).replace("&", "&amp;"), small),
                Paragraph(_safe(smell.get("reason")).replace("&", "&amp;").replace("<", "&lt;"), small),
            ])
            added += 1
        if added >= smell_limit:
            break

    if added:
        elements.append(PageBreak())
        elements.append(Paragraph("Detected Smells", h2))
        if stats["smell_total"] > smell_limit:
            elements.append(Paragraph(
                f"Showing first {smell_limit} of {stats['smell_total']} smells.",
                small,
            ))
        smell_table = Table(
            smell_rows,
            colWidths=[1.6 * inch, 0.5 * inch, 1.6 * inch, 3.5 * inch],
        )
        smell_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F766E")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        elements.append(smell_table)

    doc.build(elements)
    buf.seek(0)

    # Sanity: PDF magic bytes
    head = buf.read(5)
    buf.seek(0)
    if head != b"%PDF-":
        raise RuntimeError("Generated PDF is invalid (missing %PDF- header)")

    return buf, "application/pdf", "smell-report.pdf"


def _md_escape(text: Any) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


def build_markdown(results: Dict[str, Any]) -> Tuple[BytesIO, str, str]:
    """Human-readable Markdown report (paper Section 4.3)."""
    stats = _stats(results)
    lines: List[str] = [
        "# Gauge Test-Smell Analysis Report",
        "",
        f"_Generated {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} · "
        f"source {_md_escape(results.get('timestamp'))}_",
        "",
        "## Overview",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Total Specs | {stats['total']} |",
        f"| Clean Specs | {stats['passed']} |",
        f"| Specs With Smells | {stats['failed']} |",
        f"| Total Smells | {stats['smell_total']} |",
        f"| Clean Rate % | {stats['pass_rate']} |",
        "",
        "## Detected Smells",
    ]
    any_smells = False
    for test in results.get("tests") or []:
        smells = test.get("smellDetails") or []
        if not smells:
            continue
        any_smells = True
        lines += ["", f"### {_md_escape(test.get('name'))}  ({len(smells)} smells)", "",
                  "| Line | Severity | Smell Type | Recommendation |",
                  "|---|---|---|---|"]
        for s in smells:
            lines.append(
                f"| {s.get('line', '')} | {s.get('severity', 'Medium')} | "
                f"{_md_escape(s.get('type'))} | {_md_escape(s.get('reason'))} |")
    if not any_smells:
        lines += ["", "_No smells detected._"]
    text = "\n".join(lines) + "\n"
    buf = BytesIO(text.encode("utf-8"))
    buf.seek(0)
    return buf, "text/markdown; charset=utf-8", "smell-report.md"


def _html_escape(text: Any) -> str:
    return (str(text or "").replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def build_html(results: Dict[str, Any]) -> Tuple[BytesIO, str, str]:
    """Self-contained human-readable HTML report (paper Section 4.3)."""
    stats = _stats(results)
    sev_color = {"High": "#dc2626", "Medium": "#d97706", "Low": "#2563eb"}
    rows_html = []
    for test in results.get("tests") or []:
        smells = test.get("smellDetails") or []
        if not smells:
            continue
        rows_html.append(f'<h3>{_html_escape(test.get("name"))} '
                         f'<small>({len(smells)} smells)</small></h3>')
        rows_html.append('<table><thead><tr><th>Line</th><th>Severity</th>'
                         '<th>Smell Type</th><th>Recommendation</th></tr></thead><tbody>')
        for s in smells:
            sev = s.get("severity", "Medium")
            rows_html.append(
                f'<tr><td>{_html_escape(s.get("line"))}</td>'
                f'<td style="color:{sev_color.get(sev, "#555")};font-weight:600">{_html_escape(sev)}</td>'
                f'<td>{_html_escape(s.get("type"))}</td>'
                f'<td>{_html_escape(s.get("reason"))}</td></tr>')
        rows_html.append("</tbody></table>")
    if not rows_html:
        rows_html.append("<p><em>No smells detected.</em></p>")

    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Gauge Test-Smell Analysis Report</title>
<style>
 body{{font-family:system-ui,Segoe UI,Arial,sans-serif;margin:2rem;color:#0f172a}}
 h1{{color:#0f766e}} h3{{margin-top:1.5rem}}
 table{{border-collapse:collapse;width:100%;margin:.5rem 0 1.5rem}}
 th,td{{border:1px solid #cbd5e1;padding:6px 9px;text-align:left;font-size:14px;vertical-align:top}}
 th{{background:#0f766e;color:#fff}}
 .summary td{{font-weight:600}}
</style></head><body>
<h1>Gauge Test-Smell Analysis Report</h1>
<p>Generated {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} · source {_html_escape(results.get('timestamp'))}</p>
<h2>Overview</h2>
<table class="summary"><tbody>
 <tr><td>Total Specs</td><td>{stats['total']}</td></tr>
 <tr><td>Clean Specs</td><td>{stats['passed']}</td></tr>
 <tr><td>Specs With Smells</td><td>{stats['failed']}</td></tr>
 <tr><td>Total Smells</td><td>{stats['smell_total']}</td></tr>
 <tr><td>Clean Rate %</td><td>{stats['pass_rate']}</td></tr>
</tbody></table>
<h2>Detected Smells</h2>
{''.join(rows_html)}
</body></html>
"""
    buf = BytesIO(html.encode("utf-8"))
    buf.seek(0)
    return buf, "text/html; charset=utf-8", "smell-report.html"
