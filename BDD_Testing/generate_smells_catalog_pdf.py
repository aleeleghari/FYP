#!/usr/bin/env python
"""Generate a PDF catalog of smells detected by the BDD Smell Detector."""

from __future__ import annotations

import os
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    KeepTogether,
)

# Smell name → one simple sentence anyone can understand
SMELLS = [
    # Language & step quality
    ("Ambiguous Language", "The step uses vague words that make the test unclear.", "Step quality"),
    ("Generic Step Name", "The step name is too vague to describe what should happen.", "Step quality"),
    ("Multiple Actions in Step", "One step tries to do several actions at once.", "Step quality"),
    ("Long Step", "A single step is too long to read easily.", "Step quality"),
    ("Excessive Parameters", "One step takes too many parameters.", "Step quality"),
    ("Magic Value", "Unexplained numbers or emails are hard-coded in a step.", "Step quality"),
    ("Hard-Coded Data", "Sensitive or fixed values are written directly into the step.", "Hard-coded values"),
    ("Hard-Coded URL", "A full web or file address is written directly into the test.", "Hard-coded values"),
    ("Hard-Coded Path", "A full file path is written directly into the test.", "Hard-coded values"),
    # Assertions & logic
    ("Unclear Assertion", "A check step does not say what the expected result is.", "Assertions & logic"),
    ("Missing Assertion", "A multi-step scenario never checks an expected result.", "Assertions & logic"),
    ("Assertion Roulette", "A scenario piles on many checks without a clear focus.", "Assertions & logic"),
    ("Conditional Logic", "The step describes branching instead of a clear path.", "Assertions & logic"),
    ("External Resource Dependency", "The test depends on outside systems such as APIs or databases.", "Assertions & logic"),
    # Structure
    ("Empty Step", "A step marker exists but has no text.", "Structure"),
    ("Trailing Empty Step", "A scenario ends with a blank step.", "Structure"),
    ("Empty Scenario", "A scenario heading has no steps under it.", "Structure"),
    ("Empty Specification", "The whole specification file has no content.", "Structure"),
    ("Long Scenario", "A scenario has too many steps and should be split.", "Structure"),
    ("Long Specification", "A specification file is too large overall.", "Structure"),
    ("Duplicate Step", "The same step is repeated inside one scenario.", "Structure"),
    ("Duplicate Scenario", "Two scenarios in a file share the same title.", "Structure"),
    ("Duplicate Specification", "Two specification files share the same title.", "Structure"),
    ("Inconsistent Naming", "A scenario title is too generic or unclear.", "Structure"),
    # Tables
    ("Malformed Table", "The data table is broken or incomplete.", "Data tables"),
    ("Empty Data Table", "A table has a header but no data rows.", "Data tables"),
    ("Empty Table Cell", "A table cell that should hold a value is blank.", "Data tables"),
    ("Inconsistent Columns", "A table row does not match the header column count.", "Data tables"),
    ("Inconsistent Data Type", "A table column mixes numbers with unexpected text (for example char instead of int).", "Data tables"),
    ("Large Data Table", "A data table has too many example rows.", "Data tables"),
    # Gauge / tags / params
    ("Invalid Gauge Syntax", "The file breaks basic Gauge or Markdown rules.", "Gauge syntax"),
    ("Missing Parameter", "A step parameter is empty or missing from the following table.", "Gauge syntax"),
    ("Invalid Placeholder", "Placeholders are nested or malformed.", "Gauge syntax"),
    ("Duplicate Tags", "The same tag is listed more than once.", "Gauge syntax"),
    ("Empty Tags", "A tags line is present but empty.", "Gauge syntax"),
]


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "TitleCustom",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=20,
            textColor=colors.HexColor("#0f766e"),
            alignment=TA_CENTER,
            spaceAfter=6,
        ),
        "subtitle": ParagraphStyle(
            "Subtitle",
            parent=base["Normal"],
            fontSize=11,
            textColor=colors.HexColor("#475569"),
            alignment=TA_CENTER,
            spaceAfter=16,
        ),
        "h2": ParagraphStyle(
            "H2Custom",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=13,
            textColor=colors.HexColor("#0f172a"),
            spaceBefore=14,
            spaceAfter=8,
        ),
        "body": ParagraphStyle(
            "BodyCustom",
            parent=base["Normal"],
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#334155"),
            spaceAfter=6,
        ),
        "cell": ParagraphStyle(
            "Cell",
            parent=base["Normal"],
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#1e293b"),
        ),
        "cell_name": ParagraphStyle(
            "CellName",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#0f766e"),
        ),
        "footer": ParagraphStyle(
            "Footer",
            parent=base["Normal"],
            fontSize=8,
            textColor=colors.HexColor("#64748b"),
            alignment=TA_CENTER,
        ),
    }


def build_pdf(output_path: str) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(output_path)) or ".", exist_ok=True)
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=1.6 * cm,
        rightMargin=1.6 * cm,
        topMargin=1.6 * cm,
        bottomMargin=1.8 * cm,
        title="BDD Smell Detector — Supported Smells",
        author="BDD Smell Detector",
    )
    styles = _styles()
    story = []

    story.append(Paragraph("BDD Smell Detector", styles["title"]))
    story.append(Paragraph("Supported Test Smells in Gauge Specifications", styles["subtitle"]))
    story.append(
        Paragraph(
            f"Generated on {datetime.now().strftime('%d %B %Y')} · Spec smell analysis phase "
            f"(step text, scenarios, tables, and Gauge syntax).",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            f"This tool currently detects <b>{len(SMELLS)}</b> kinds of test smells "
            "inside <b>.spec</b> files. It reads the latest file contents from disk and "
            "reports each issue with the affected line.",
            styles["body"],
        )
    )

    # Summary by category
    categories: dict[str, list] = {}
    for name, meaning, cat in SMELLS:
        categories.setdefault(cat, []).append((name, meaning))

    story.append(Paragraph("Summary by category", styles["h2"]))
    summary_data = [
        [
            Paragraph("<b>Category</b>", styles["cell"]),
            Paragraph("<b>Count</b>", styles["cell"]),
            Paragraph("<b>Focus</b>", styles["cell"]),
        ]
    ]
    focus = {
        "Step quality": "How clearly each step is written",
        "Hard-coded values": "Values that should be parameters instead",
        "Assertions & logic": "Checks, branching, and external dependencies",
        "Structure": "Empty, long, or duplicated scenarios and steps",
        "Data tables": "Broken, empty, or inconsistent tables",
        "Gauge syntax": "Tags, parameters, and Markdown/Gauge rules",
    }
    for cat, items in categories.items():
        summary_data.append([
            Paragraph(cat, styles["cell"]),
            Paragraph(str(len(items)), styles["cell"]),
            Paragraph(focus.get(cat, ""), styles["cell"]),
        ])

    summary = Table(summary_data, colWidths=[4.2 * cm, 2 * cm, 11 * cm])
    summary.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f8fafc")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#f8fafc"), colors.white]),
    ]))
    story.append(summary)

    # Full catalog
    story.append(Paragraph("Full smell catalog", styles["h2"]))
    story.append(
        Paragraph(
            "Each row is one smell the analyzer can report. Descriptions are written in "
            "simple language for review with supervisors and teammates.",
            styles["body"],
        )
    )

    header = [
        Paragraph("<b>#</b>", styles["cell"]),
        Paragraph("<b>Smell</b>", styles["cell"]),
        Paragraph("<b>What it means</b>", styles["cell"]),
        Paragraph("<b>Category</b>", styles["cell"]),
    ]
    rows = [header]
    for i, (name, meaning, cat) in enumerate(SMELLS, 1):
        rows.append([
            Paragraph(str(i), styles["cell"]),
            Paragraph(name, styles["cell_name"]),
            Paragraph(meaning, styles["cell"]),
            Paragraph(cat, styles["cell"]),
        ])

    catalog = Table(rows, colWidths=[1.0 * cm, 4.6 * cm, 9.0 * cm, 2.8 * cm], repeatRows=1)
    catalog.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#115e59")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f0fdfa")]),
    ]))
    story.append(catalog)

    story.append(Spacer(1, 12))
    story.append(Paragraph("Notes for evaluators", styles["h2"]))
    story.append(
        Paragraph(
            "• This catalog covers <b>Phase 1 — Spec smell detection</b> only "
            "(issues found inside Gauge <font face='Courier'>.spec</font> files).",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "• Phase 2 work (TF-IDF / embeddings, cosine similarity, traceability matrix, "
            "orphaned steps vs code) is separate and is not required for this smell list.",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "• <b>Inconsistent Data Type</b> covers cases such as changing a numeric "
            "(int) table value to text (char/string), e.g. <font face='Courier'>100</font> → "
            "<font face='Courier'>we</font>.",
            styles["body"],
        )
    )

    def _footer(canvas, doc_):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawCentredString(
            A4[0] / 2,
            12 * mm,
            f"BDD Smell Detector · Supported Smells · Page {doc_.page}",
        )
        canvas.restoreState()

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return os.path.abspath(output_path)


def main() -> int:
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Supported_Smells_Catalog.pdf")
    path = build_pdf(out)
    print(f"PDF written to: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
