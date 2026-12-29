"""Build docs/project_report.pdf from measured artefacts and real screenshots.

Run from the project root (inside the project venv):
    .\\.venv\\Scripts\\python.exe scripts\\build_report.py

Layout lives in scripts/report_style.py; sections live in scripts/report_part1.py
through report_part5.py. Every number is read from, or asserted against, the
recorded evidence in evaluation/results/ and docs/screenshots/ui_smoke_results.json.
The script never runs the evaluation harness or modifies any result file.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from reportlab.lib.units import inch  # noqa: E402
from reportlab.pdfgen import canvas as pdfcanvas  # noqa: E402
from reportlab.platypus import (  # noqa: E402
    BaseDocTemplate,
    Frame,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
)

from report_style import (  # noqa: E402
    BORDER,
    DEEP_NAVY,
    GRAY,
    LIGHT_GRAY,
    MARGIN,
    OUT,
    PAGE_H,
    PAGE_W,
    PANEL_LINE,
    SUB_TEXT,
    TEAL,
    TEAL_BRIGHT,
    WHITE,
    CONTENT_W,
)
import report_part1 as p1  # noqa: E402
import report_part2 as p2  # noqa: E402
import report_part3 as p3  # noqa: E402
import report_part4 as p4  # noqa: E402
import report_part5 as p5  # noqa: E402


# ---------------------------------------------------------------------------
# Page decoration
# ---------------------------------------------------------------------------
def draw_cover(canv: pdfcanvas.Canvas, doc) -> None:
    canv.saveState()
    canv.setFillColor(DEEP_NAVY)
    canv.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)
    # Top accent bars
    canv.setFillColor(TEAL)
    canv.rect(0, PAGE_H - 9, PAGE_W, 9, fill=1, stroke=0)
    canv.setFillColor(TEAL_BRIGHT)
    canv.rect(0, PAGE_H - 12, PAGE_W * 0.34, 3, fill=1, stroke=0)
    # Left spine accent beside the title block
    canv.setFillColor(TEAL)
    canv.rect(MARGIN, PAGE_H - 0.78 * inch, 2.2, 0.50 * inch, fill=1, stroke=0)
    # Footer line and text
    canv.setStrokeColor(PANEL_LINE)
    canv.setLineWidth(0.6)
    canv.line(MARGIN, 0.72 * inch, PAGE_W - MARGIN, 0.72 * inch)
    canv.setFillColor(SUB_TEXT)
    canv.setFont("Helvetica", 7.4)
    canv.drawString(MARGIN, 0.48 * inch, "Intelligent Document Assistant  |  MVP v1.0 Project Report  |  Local-first, private repository, no public deployment")
    canv.setFillColor(LIGHT_GRAY)
    canv.drawRightString(PAGE_W - MARGIN, 0.48 * inch, "Page 1")
    canv.restoreState()


def draw_body(canv: pdfcanvas.Canvas, doc) -> None:
    canv.saveState()
    # Header
    canv.setStrokeColor(BORDER)
    canv.setLineWidth(0.5)
    canv.line(MARGIN, PAGE_H - 0.66 * inch, PAGE_W - MARGIN, PAGE_H - 0.66 * inch)
    canv.setFont("Helvetica", 7.4)
    canv.setFillColor(GRAY)
    canv.drawString(MARGIN, PAGE_H - 0.58 * inch, "Intelligent Document Assistant  |  MVP Project Report")
    canv.setFillColor(LIGHT_GRAY)
    canv.drawRightString(PAGE_W - MARGIN, PAGE_H - 0.58 * inch, "Version 1.0  |  29 December 2026")
    # Footer
    canv.setStrokeColor(BORDER)
    canv.line(MARGIN, 0.68 * inch, PAGE_W - MARGIN, 0.68 * inch)
    canv.setFont("Helvetica", 7.2)
    canv.setFillColor(GRAY)
    canv.drawString(MARGIN, 0.48 * inch, "Default provider: mock (deterministic extractive, not generative)  |  Live Gemini evaluation: BLOCKED  |  Measured results: 28 Dec 2026 (UTC)")
    canv.setFillColor(LIGHT_GRAY)
    canv.drawRightString(PAGE_W - MARGIN, 0.48 * inch, f"Page {doc.page}")
    canv.restoreState()


def _flatten(items):
    out = []
    for item in items:
        if isinstance(item, (list, tuple)):
            out.extend(_flatten(item))
        elif item is not None:
            out.append(item)
    return out


def build_story():
    story = []
    p1.cover(story)
    story.append(NextPageTemplate("Body"))
    story.append(PageBreak())
    p1.contents(story)
    story.append(PageBreak())
    p1.abstract(story)
    p1.introduction(story)
    p1.related_work(story)
    p1.requirements(story)
    p2.design(story)
    p2.methodology(story)
    p3.implementation(story)
    p4.evaluation(story)
    p5.security(story)
    p5.limitations(story)
    p5.conclusion(story)
    story.append(PageBreak())
    p5.references(story)
    story.append(PageBreak())
    p5.appendix(story)
    return _flatten(story)


def main() -> None:
    cover_frame = Frame(
        MARGIN,
        0.82 * inch,
        CONTENT_W,
        PAGE_H - 0.80 * inch - 0.86 * inch,
        id="cover",
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    body_frame = Frame(
        MARGIN,
        0.84 * inch,
        CONTENT_W,
        PAGE_H - 0.92 * inch - 0.84 * inch,
        id="body",
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    doc = BaseDocTemplate(
        str(OUT),
        pagesize=(PAGE_W, PAGE_H),
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=0.92 * inch,
        bottomMargin=0.84 * inch,
        title="Intelligent Document Assistant - MVP Project Report",
        author="Kavin Anand (single-session MVP implementation, AI-assisted)",
        subject="Local-first PDF question answering with page citations and evidence-gated refusal (mock provider; live Gemini blocked)",
        keywords="RAG, PDF QA, FAISS, MiniLM, citations, refusal, evaluation, mock provider",
        creator="scripts/build_report.py (ReportLab)",
    )
    doc.addPageTemplates(
        [
            PageTemplate(id="Cover", frames=[cover_frame], onPage=draw_cover),
            PageTemplate(id="Body", frames=[body_frame], onPage=draw_body),
        ]
    )
    story = build_story()
    doc.build(story)
    print(f"Wrote {OUT}")
    print(f"Pages: {doc.page}")


if __name__ == "__main__":
    main()
