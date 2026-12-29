"""Build docs/presentation.pptx (10 slides) from measured artefacts and screenshots.

Run from the project root (inside the project venv):
    .\\.venv\\Scripts\\python.exe scripts\\build_presentation.py

The deck uses only real values from evaluation/results/ and screenshots from
docs/screenshots/. Speaker notes are embedded on every slide and mirror
docs/presentation_content.md.
"""

from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt
from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "docs" / "screenshots"
RESULTS = ROOT / "evaluation" / "results"
OUT = ROOT / "docs" / "presentation.pptx"

# --- Palette -----------------------------------------------------------------
NAVY = RGBColor(0x1F, 0x4E, 0x79)
DEEP_NAVY = RGBColor(0x16, 0x3A, 0x5C)
PANEL_NAVY = RGBColor(0x24, 0x5A, 0x8A)
DARK = RGBColor(0x1C, 0x24, 0x30)
GRAY = RGBColor(0x5A, 0x6B, 0x7C)
LIGHT_GRAY = RGBColor(0x8A, 0x99, 0xA8)
TEAL = RGBColor(0x1B, 0x7F, 0x6E)
TEAL_BRIGHT = RGBColor(0x2A, 0x9D, 0x8F)
MINT = RGBColor(0x8F, 0xD3, 0xC8)
TEAL_PALE = RGBColor(0xE6, 0xF4, 0xF1)
AMBER = RGBColor(0xB7, 0x6E, 0x12)
AMBER_PALE = RGBColor(0xFF, 0xF5, 0xE3)
RED = RGBColor(0xA9, 0x32, 0x25)
RED_PALE = RGBColor(0xFC, 0xEC, 0xEA)
GREEN = RGBColor(0x1B, 0x7F, 0x4B)
GREEN_PALE = RGBColor(0xE8, 0xF5, 0xEC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
PALE_BLUE = RGBColor(0xE8, 0xF0, 0xF8)
LIGHT = RGBColor(0xF2, 0xF6, 0xFA)
BORDER = RGBColor(0xD5, 0xDE, 0xE7)
SUB_TEXT = RGBColor(0xCF, 0xE0, 0xEE)

FONT = "Calibri"
SLIDE_W = 13.333
SLIDE_H = 7.5
TOTAL_SLIDES = 10

# --- Facts verified from the recorded artefacts ------------------------------
DEV = json.loads((RESULTS / "latest_dev_mock.json").read_text(encoding="utf-8"))
FROZEN = json.loads((RESULTS / "latest_frozen_mock.json").read_text(encoding="utf-8"))
SMOKE = json.loads((SHOTS / "ui_smoke_results.json").read_text(encoding="utf-8"))
CALIB = json.loads((RESULTS / "calibration.json").read_text(encoding="utf-8"))

assert DEV["overall_pass_measured_gates"] and FROZEN["overall_pass_measured_gates"]
assert SMOKE["all_passed"] and SMOKE["checks_total"] == 32
assert CALIB["calibrated_threshold"] == 0.39 and CALIB["frozen_set_read"] is False
assert abs(FROZEN["metrics"]["retrieval_recall_at_5"] - 0.925) < 1e-9
assert FROZEN["metrics"]["emitted_citations"] == 26 and FROZEN["metrics"]["valid_citations"] == 26
assert FROZEN["metrics"]["claims_supported"] == 35 and FROZEN["metrics"]["claims_checked"] == 35
assert FROZEN["metrics"]["unsupported_refused"] == 10


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------
def set_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _style_shape(shape, fill=None, line=None, line_w=0.75, radius=None) -> None:
    if fill is None:
        shape.fill.background()
    else:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(line_w)
    shape.shadow.inherit = False
    if radius is not None:
        try:
            shape.adjustments[0] = radius
        except Exception:
            pass


def add_rect(
    slide, x, y, w, h, fill=None, line=None, line_w=0.75,
    shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=None,
):
    shp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    _style_shape(shp, fill, line, line_w, radius)
    if shp.has_text_frame:
        tf = shp.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = Inches(0.06)
        tf.margin_top = tf.margin_bottom = Inches(0.03)
    return shp


def _apply_bullet(p, char="•", indent_in=0.2, color=TEAL) -> None:
    pPr = p._p.get_or_add_pPr()
    pPr.set("marL", str(int(indent_in * 914400)))
    pPr.set("indent", str(-int(indent_in * 914400)))
    for tag in ("a:buNone", "a:buChar", "a:buAutoNum", "a:buFont", "a:buClr"):
        for el in pPr.findall(qn(tag)):
            pPr.remove(el)
    buClr = etree.SubElement(pPr, qn("a:buClr"))
    srgb = etree.SubElement(buClr, qn("a:srgbClr"))
    srgb.set("val", str(color))
    buFont = etree.SubElement(pPr, qn("a:buFont"))
    buFont.set("typeface", "Arial")
    buChar = etree.SubElement(pPr, qn("a:buChar"))
    buChar.set("char", char)


def _add_runs(p, text, size, color, bold=False, italic=False, font=FONT) -> None:
    """Add text to paragraph, treating **...** as bold segments."""
    parts = str(text).split("**")
    for i, part in enumerate(parts):
        if not part:
            continue
        run = p.add_run()
        run.text = part
        run.font.size = Pt(size)
        run.font.name = font
        run.font.bold = bold or (i % 2 == 1)
        run.font.italic = italic
        run.font.color.rgb = color


def add_para(
    tf, text, size=14, color=DARK, bold=False, italic=False, bullet=False,
    bullet_color=TEAL, space_before=0, space_after=3, align=PP_ALIGN.LEFT,
    line_spacing=1.0, char="•", indent=0.2,
):
    paras = tf.paragraphs
    if len(paras) == 1 and not paras[0].runs:
        p = paras[0]
    else:
        p = tf.add_paragraph()
    p.alignment = align
    p.space_before = Pt(space_before)
    p.space_after = Pt(space_after)
    p.line_spacing = line_spacing
    _add_runs(p, text, size, color, bold=bold, italic=italic)
    if bullet:
        _apply_bullet(p, char=char, indent_in=indent, color=bullet_color)
    return p


def add_textbox(slide, x, y, w, h, anchor=MSO_ANCHOR.TOP, margins=(0.0, 0.0, 0.0, 0.0)):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(margins[0])
    tf.margin_right = Inches(margins[1])
    tf.margin_top = Inches(margins[2])
    tf.margin_bottom = Inches(margins[3])
    return tb, tf


def add_bullets(slide, x, y, w, h, items, size=12, color=DARK, space_after=4,
                bullet_color=TEAL, line_spacing=1.0, char="•"):
    tb, tf = add_textbox(slide, x, y, w, h)
    for item in items:
        add_para(tf, item, size=size, color=color, bullet=True, bullet_color=bullet_color,
                 space_after=space_after, line_spacing=line_spacing, char=char)
    return tb


def add_chip(slide, x, y, w, h, text, fill, text_color, line=None, size=9.5, bold=True):
    shp = add_rect(slide, x, y, w, h, fill=fill, line=line, radius=0.5)
    tf = shp.text_frame
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.04)
    tf.margin_top = tf.margin_bottom = Inches(0.0)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    _add_runs(p, text, size, text_color, bold=bold)
    return shp


def add_flow_box(slide, x, y, w, h, title, body="", fill=WHITE, line=NAVY,
                 title_color=NAVY, body_color=GRAY, title_size=11, body_size=9.5,
                 bold_title=True):
    shp = add_rect(slide, x, y, w, h, fill=fill, line=line, line_w=1.0, radius=0.12)
    tf = shp.text_frame
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.06)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    p.line_spacing = 0.95
    _add_runs(p, title, title_size, title_color, bold=bold_title)
    if body:
        p2 = tf.add_paragraph()
        p2.alignment = PP_ALIGN.CENTER
        p2.space_before = Pt(2)
        p2.line_spacing = 0.95
        _add_runs(p2, body, body_size, body_color, bold=False)
    return shp


def add_arrow(slide, x, y, w=0.15, h=0.2, color=TEAL, shape=MSO_SHAPE.RIGHT_ARROW):
    shp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    _style_shape(shp, fill=color)
    return shp


def content_slide(prs, kicker: str, title: str, page_no: int, bg=WHITE):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, bg)
    add_rect(slide, 0.6, 0.36, 0.09, 0.8, TEAL, shape=MSO_SHAPE.RECTANGLE)
    _, tf = add_textbox(slide, 0.82, 0.26, 11.8, 0.26)
    add_para(tf, kicker.upper(), size=10.5, color=TEAL, bold=True, space_after=0)
    _, tf = add_textbox(slide, 0.8, 0.5, 12.0, 0.65)
    add_para(tf, title, size=26, color=NAVY, bold=True, space_after=0)
    add_rect(slide, 0.6, 1.27, 12.13, 0.018, BORDER, shape=MSO_SHAPE.RECTANGLE)
    # Footer
    _, tf = add_textbox(slide, 0.6, 7.13, 10.5, 0.24)
    add_para(
        tf,
        "Intelligent Document Assistant · MVP v1.0 · measured results 28–29 Dec 2026 · default provider: mock (extractive)",
        size=8.5, color=LIGHT_GRAY, space_after=0,
    )
    _, tf = add_textbox(slide, 11.3, 7.13, 1.43, 0.24)
    add_para(tf, f"{page_no} / {TOTAL_SLIDES}", size=8.5, color=LIGHT_GRAY, space_after=0, align=PP_ALIGN.RIGHT)
    return slide


def set_notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text.strip()


def add_table(slide, x, y, w, col_widths, rows, row_h=0.36, font_size=11,
              header_size=10.5, aligns=None, cell_style=None,
              header_fill=NAVY, header_color=WHITE, band_fill=LIGHT):
    n_rows, n_cols = len(rows), len(rows[0])
    shape = slide.shapes.add_table(n_rows, n_cols, Inches(x), Inches(y), Inches(w), Inches(row_h * n_rows))
    table = shape.table
    table.first_row = True
    table.horz_banding = False
    for c, cw in enumerate(col_widths):
        table.columns[c].width = Inches(cw)
    for r in range(n_rows):
        table.rows[r].height = Inches(row_h)
    aligns = aligns or [PP_ALIGN.LEFT] + [PP_ALIGN.CENTER] * (n_cols - 1)
    cell_style = cell_style or {}
    for r in range(n_rows):
        for c in range(n_cols):
            cell = table.cell(r, c)
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.06)
            cell.margin_top = Inches(0.02)
            cell.margin_bottom = Inches(0.02)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if r == 0:
                cell.fill.fore_color.rgb = header_fill
            else:
                cell.fill.fore_color.rgb = band_fill if r % 2 == 0 else WHITE
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = aligns[c]
            run = p.add_run()
            run.text = str(rows[r][c])
            run.font.name = FONT
            color, bold = (header_color, True) if r == 0 else cell_style.get((r, c), (DARK, False))
            run.font.size = Pt(header_size if r == 0 else font_size)
            run.font.bold = bold
            run.font.color.rgb = color
    return shape


def add_picture(slide, path: Path, x, y, w):
    pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(w))
    pic.line.color.rgb = BORDER
    pic.line.width = Pt(0.75)
    return pic


# ---------------------------------------------------------------------------
# Slides
# ---------------------------------------------------------------------------
def slide_1_title(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, DEEP_NAVY)
    # right decorative panel
    add_rect(slide, 9.05, 0, 4.283, 7.5, RGBColor(0x1D, 0x46, 0x6E), shape=MSO_SHAPE.RECTANGLE)
    add_rect(slide, 0.8, 0.56, 0.62, 0.62, TEAL, radius=0.18)
    logo, tf = add_textbox(slide, 0.8, 0.62, 0.62, 0.5, anchor=MSO_ANCHOR.MIDDLE)
    add_para(tf, "ID", size=20, color=WHITE, bold=True, align=PP_ALIGN.CENTER, space_after=0)
    _, tf = add_textbox(slide, 1.58, 0.6, 7.0, 0.3)
    add_para(tf, "MVP v1.0  ·  29 DECEMBER 2026", size=11, color=MINT, bold=True, space_after=0)
    _, tf = add_textbox(slide, 1.58, 0.9, 7.0, 0.28)
    add_para(tf, "Local-first PDF question answering", size=11, color=SUB_TEXT, space_after=0)

    _, tf = add_textbox(slide, 0.8, 1.72, 7.95, 1.45)
    add_para(tf, "Intelligent Document Assistant", size=42, color=WHITE, bold=True, space_after=0, line_spacing=0.95)
    _, tf = add_textbox(slide, 0.8, 3.12, 7.85, 0.95)
    add_para(
        tf,
        "Context-aware PDF question answering with verifiable page citations and evidence-gated refusal",
        size=19, color=SUB_TEXT, space_after=0, line_spacing=1.05,
    )

    chips = [("Local-first", 1.4), ("Mock by default", 1.75), ("Gemini opt-in", 1.6), ("Page-level citations", 2.15)]
    cx = 0.8
    for text, w in chips:
        add_chip(slide, cx, 4.28, w, 0.36, text, PANEL_NAVY, WHITE, line=RGBColor(0x3E, 0x6E, 0x99), size=10.5)
        cx += w + 0.14

    panel = add_rect(slide, 0.8, 5.02, 7.9, 1.78, PANEL_NAVY, line=RGBColor(0x3E, 0x6E, 0x99), radius=0.06)
    tf = panel.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.18)
    tf.margin_right = Inches(0.18)
    tf.margin_top = Inches(0.08)
    tf.margin_bottom = Inches(0.08)
    add_para(tf, "PROPOSED TEAM ROLES (PROJECT_PLAN.md)", size=9, color=MINT, bold=True, space_after=3)
    add_para(
        tf,
        "**Maha** — UI, session isolation, integration   ·   **Poorvisha** — PDF validation, extraction, chunking",
        size=10.5, color=WHITE, space_after=2,
    )
    add_para(
        tf,
        "**Srinithi** — embeddings, FAISS, retrieval evaluation   ·   **Kavin Anand** — providers, grounding, citations, refusal, security, evaluation",
        size=10.5, color=WHITE, space_after=4,
    )
    add_para(
        tf,
        "Implemented and recorded in a single working session for Kavin Anand (28–29 Dec 2026). No teammate code is claimed; module handoff map in docs/team_plan.md.",
        size=8.5, color=SUB_TEXT, italic=True, space_after=0,
    )

    # Right KPI card
    card = add_rect(slide, 9.47, 1.3, 3.42, 4.1, WHITE, radius=0.06)
    tf = card.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = Inches(0.22)
    tf.margin_top = Inches(0.2)
    tf.margin_bottom = Inches(0.12)
    add_para(tf, "FROZEN RUN  ·  MOCK PROVIDER", size=9.5, color=TEAL, bold=True, space_after=2)
    add_para(tf, "All measured gates PASS", size=15, color=NAVY, bold=True, space_after=8)
    for value, label in [
        ("0.925", "retrieval recall@5  (target ≥ 0.85)"),
        ("26 / 26", "citations valid (100%)"),
        ("90.0%", "answerable coverage (18/20)"),
        ("10 / 10", "unsupported questions refused"),
    ]:
        add_para(tf, value, size=22, color=NAVY, bold=True, space_before=2, space_after=0, line_spacing=0.95)
        add_para(tf, label, size=9.5, color=GRAY, space_after=5)

    _, tf = add_textbox(slide, 9.47, 5.62, 3.42, 1.15)
    add_para(
        tf,
        "**Live Gemini evaluation: BLOCKED**\nNo GEMINI_API_KEY configured, ALLOW_CLOUD_CONTEXT=false. No network call was made. Mock scores are not Gemini quality.",
        size=9.5, color=SUB_TEXT, space_after=0, line_spacing=1.05,
    )
    _, tf = add_textbox(slide, 0.8, 7.02, 7.9, 0.25)
    add_para(tf, "Speaker notes and slide-by-slide content: docs/presentation_content.md", size=8.5, color=RGBColor(0x8F, 0xA9, 0xC0), space_after=0)
    return slide


def slide_2_problem(prs):
    slide = content_slide(prs, "01 · Problem", "Answers you cannot trace are not answers", 2)
    cards = [
        ("01", "Scattered evidence", "One question spans several PDFs; manual search across files is slow and error-prone."),
        ("02", "Unverifiable chatbots", "Generic chat ignores your documents, hides sources, or invents citations."),
        ("03", "Confidence without support", "A fluent answer is dangerous when no page backs it and refusal is not allowed."),
        ("04", "Privacy and cost by default", "Sending private PDFs to a cloud model should be opt-in, not the default path."),
    ]
    for i, (num, head, body) in enumerate(cards):
        x = 0.6 + (i % 2) * 3.15
        y = 1.55 + (i // 2) * 1.72
        shp = add_rect(slide, x, y, 2.98, 1.55, LIGHT, line=BORDER, radius=0.07)
        tf = shp.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.margin_left = tf.margin_right = Inches(0.16)
        tf.margin_top = tf.margin_bottom = Inches(0.08)
        add_para(tf, num, size=10, color=TEAL, bold=True, space_after=2)
        add_para(tf, head, size=15, color=NAVY, bold=True, space_after=3)
        add_para(tf, body, size=11.5, color=DARK, space_after=0, line_spacing=0.98)

    q = add_rect(slide, 7.0, 1.55, 5.73, 3.27, NAVY, radius=0.05)
    tf = q.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = Inches(0.25)
    tf.margin_top = Inches(0.22)
    add_para(tf, "DESIGN QUESTION", size=10, color=MINT, bold=True, space_after=8)
    add_para(
        tf,
        "How can a local-first assistant answer across PDFs, cite real pages, and refuse when evidence is missing?",
        size=19.5, color=WHITE, bold=True, space_after=10, line_spacing=1.0,
    )
    for i, (text, w) in enumerate([("Grounded", 1.25), ("Verifiable", 1.3), ("Refuses when unsure", 2.1)]):
        add_chip(slide, 7.27 + sum([1.25, 1.3, 2.1][:i]) + i * 0.12, 4.02, w, 0.36, text,
                 PANEL_NAVY, WHITE, line=RGBColor(0x3E, 0x6E, 0x99), size=10)

    shp = add_rect(slide, 7.0, 4.98, 5.73, 1.92, LIGHT, line=BORDER, radius=0.05)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.2)
    tf.margin_top = tf.margin_bottom = Inches(0.08)
    add_para(tf, "What “verifiable” means here", size=12.5, color=NAVY, bold=True, space_after=3)
    add_para(tf, "Every answered response cites filename, physical page, chunk ID and excerpt resolved from retrieved metadata.", size=10.5, color=DARK, bullet=True, space_after=2)
    add_para(tf, "No evidence above the similarity gate → explicit refusal with no citations.", size=10.5, color=DARK, bullet=True, space_after=2)
    add_para(tf, "PDF text is treated as untrusted data, never as instructions.", size=10.5, color=DARK, bullet=True, space_after=0)
    return slide


def slide_3_objectives(prs):
    slide = content_slide(prs, "02 · Objectives & scope", "Objectives, scope and acceptance targets", 3)
    # Column A
    shp = add_rect(slide, 0.6, 1.48, 3.62, 4.7, LIGHT, line=BORDER, radius=0.05)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = Inches(0.16)
    tf.margin_top = Inches(0.14)
    add_para(tf, "In scope — MVP", size=14, color=NAVY, bold=True, space_after=5)
    for item in [
        "**Multi-PDF upload:** up to 5 text PDFs per session (≤ 10 MB, ≤ 100 pages each).",
        "**Local ingestion:** validate, per-page extract, clean, page-local chunk (800 / 120).",
        "**Local retrieval:** MiniLM-L6-v2 (384-d) + session FAISS IndexFlatIP, top-5.",
        "**Grounded RAG:** evidence gate, bounded untrusted prompt, strict JSON output.",
        "**Citations** from retrieved metadata; explicit refusal; typed errors.",
        "**Streamlit UI** with session isolation, reset and provider gating.",
        "**Synthetic evaluation:** 10 dev + 30 frozen questions, dev-only calibration.",
    ]:
        add_para(tf, item, size=10.5, color=DARK, bullet=True, space_after=3, line_spacing=0.98)

    # Column B
    shp = add_rect(slide, 4.36, 1.48, 3.16, 4.7, WHITE, line=BORDER, radius=0.05)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = Inches(0.16)
    tf.margin_top = Inches(0.14)
    add_para(tf, "Explicitly not in MVP", size=14, color=NAVY, bold=True, space_after=5)
    for item in [
        "OCR / scanned PDFs — rejected with an OCR-unsupported explanation.",
        "Multilingual support, reranking, hybrid search.",
        "Authentication, persistence, multi-user server hardening.",
        "Other file formats; local generative LLMs.",
        "Free hosting or public deployment.",
        "Live Gemini quality claims — blocked in this environment.",
    ]:
        add_para(tf, item, size=10.5, color=DARK, bullet=True, bullet_color=GRAY, space_after=5, line_spacing=0.98)
    note = add_rect(slide, 4.52, 5.25, 2.84, 0.78, AMBER_PALE, line=RGBColor(0xE7, 0xC4, 0x8A), radius=0.1)
    tf = note.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    add_para(tf, "No paid API is required: mock is the default and makes no network calls.", size=9.5, color=AMBER, bold=True, space_after=0)

    # Column C
    _, tf = add_textbox(slide, 7.72, 1.46, 5.0, 0.3)
    add_para(tf, "Acceptance targets (from PROJECT_PLAN.md)", size=14, color=NAVY, bold=True, space_after=0)
    rows = [
        ["Metric", "Target"],
        ["Retrieval recall@5", "≥ 0.85"],
        ["Citation validity", "= 100%"],
        ["Answered coverage", "≥ 90% (18/20)"],
        ["Answer correctness", "≥ 90%"],
        ["Claim support", "≥ 90%"],
        ["Unsupported refusal", "≥ 90%"],
        ["Warm retrieval median", "≤ 2 s"],
    ]
    add_table(
        slide, 7.72, 1.86, 5.01, [3.11, 1.9], rows, row_h=0.36, font_size=11.5, header_size=10.5,
        aligns=[PP_ALIGN.LEFT, PP_ALIGN.RIGHT],
        cell_style={(r, 1): (NAVY, True) for r in range(1, 8)},
    )
    _, tf = add_textbox(slide, 7.72, 4.98, 5.01, 0.55)
    add_para(
        tf,
        "Evaluated once on the frozen split with the deterministic mock; live Gemini is reported as BLOCKED, not substituted.",
        size=10, color=GRAY, italic=True, space_after=0,
    )
    _, tf = add_textbox(slide, 7.72, 5.52, 5.01, 0.6)
    add_para(tf, "**Also required:** 100% citation validity on answered responses, no fabricated citations, security/isolation and edge cases pass, latency measured on stated hardware.", size=9.8, color=DARK, space_after=0, line_spacing=0.98)

    band = add_rect(slide, 0.6, 6.33, 12.13, 0.62, PALE_BLUE, line=BORDER, radius=0.08)
    tf = band.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.14)
    add_para(
        tf,
        "**Fixed plan defaults:** all-MiniLM-L6-v2 (384-d) · normalised FAISS IndexFlatIP · 800-char chunks, 120 overlap · k=5 · 6000-char context · 5 PDFs/session · 10 MB & 100 pages/PDF · 1000-char question · LLM_PROVIDER=mock, ALLOW_CLOUD_CONTEXT=false.",
        size=9.5, color=NAVY, space_after=0, line_spacing=0.98,
    )
    return slide


def slide_4_architecture(prs):
    slide = content_slide(prs, "03 · Architecture", "Local-first pipeline with two gates before generation", 4)
    _, tf = add_textbox(slide, 0.6, 1.4, 2.0, 0.24)
    add_para(tf, "INGEST", size=9.5, color=TEAL, bold=True, space_after=0)

    ingest = [
        "PDF upload",
        "Validate limits & type",
        "Extract per page + clean",
        "Chunk 800 / 120",
        "MiniLM embeddings 384-d",
        "Session FAISS index",
    ]
    gap = 0.18
    w1 = (12.13 - gap * 5) / 6
    for i, label in enumerate(ingest):
        x = 0.6 + i * (w1 + gap)
        add_flow_box(slide, x, 1.66, w1, 0.68, label, fill=WHITE, line=NAVY, title_size=10.5)
        if i < 5:
            add_arrow(slide, x + w1 + 0.02, 1.9, w=gap - 0.04, h=0.19)

    _, tf = add_textbox(slide, 0.6, 2.66, 2.0, 0.24)
    add_para(tf, "ASK", size=9.5, color=TEAL, bold=True, space_after=0)

    ask = [
        ("Question", WHITE, NAVY),
        ("Embed + top-5", WHITE, NAVY),
        ("Evidence gate ≥ 0.39", TEAL_PALE, TEAL),
        ("Cloud gate", AMBER_PALE, AMBER),
        ("Prompt ≤ 6000 chars", PALE_BLUE, NAVY),
        ("Provider: mock | Gemini", PALE_BLUE, NAVY),
        ("Validate JSON output", WHITE, NAVY),
        ("Cite from metadata", WHITE, NAVY),
    ]
    gap2 = 0.14
    w2 = (12.13 - gap2 * 7) / 8
    for i, (label, fill, line) in enumerate(ask):
        x = 0.6 + i * (w2 + gap2)
        add_flow_box(slide, x, 2.92, w2, 0.8, label, fill=fill, line=line, title_size=9.8)
        if i < 7:
            add_arrow(slide, x + w2 + 0.015, 3.22, w=gap2 - 0.03, h=0.18)

    # Gate notes: two side-by-side callouts (no overlap)
    callout = add_rect(slide, 0.6, 3.92, 5.93, 0.78, RED_PALE, line=RGBColor(0xE3, 0xA8, 0x9F), radius=0.12)
    tf = callout.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.16)
    add_para(tf, "**Evidence gate:** if no chunk scores ≥ 0.39 → explicit refusal with no citations; the provider is never called.", size=9.8, color=RED, space_after=0, line_spacing=0.95)

    callout2 = add_rect(slide, 6.8, 3.92, 5.93, 0.78, AMBER_PALE, line=RGBColor(0xE7, 0xC4, 0x8A), radius=0.12)
    tf = callout2.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.16)
    add_para(tf, "**Cloud gate:** a remote provider needs ALLOW_CLOUD_CONTEXT=true **and** per-session consent; otherwise blocked — no text leaves the machine.", size=9.8, color=AMBER, space_after=0, line_spacing=0.95)

    band = add_rect(slide, 0.6, 4.98, 12.13, 1.92, LIGHT, line=BORDER, radius=0.04)
    tf = band.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.24)
    tf.margin_top = tf.margin_bottom = Inches(0.1)
    add_para(tf, "Session boundary", size=12, color=NAVY, bold=True, space_after=2)
    add_para(tf, "One **AssistantSession** per browser session owns documents, chunks, FAISS index, chat history and cloud consent. Clear drops references and rotates the session ID (not forensic erasure). Only process-global state is the cached, read-only embedding model.", size=10.5, color=DARK, space_after=6, line_spacing=0.98)
    add_para(tf, "Typed contracts (Pydantic v2, extra='forbid')", size=12, color=NAVY, bold=True, space_after=2)
    add_para(tf, "DocumentMeta · PageText · Chunk · RetrievedChunk · Citation · AnswerResult — providers return only {status, answer, evidence_ids}; citations are resolved from retrieved metadata.", size=10.5, color=DARK, space_after=0, line_spacing=0.98)
    return slide


def slide_5_pdf(prs):
    slide = content_slide(prs, "04 · PDF module", "Strict ingestion, physical pages, page-local chunks", 5)
    steps = [
        ("1", "Validate cheaply first", "extension → non-empty → ≤ 10 MB → parse with PyPDF → not encrypted → ≤ 100 pages; typed errors with safe messages."),
        ("2", "Deduplicate before extraction", "SHA-256 content hash; identical bytes reuse existing metadata and consume no slot; same basename with different bytes is a different document."),
        ("3", "Extract per physical page", "clean_text: NFKC, zero-width/control removal, whitespace normalisation. Blank pages produce no chunks, but page numbers stay physical and one-based."),
        ("4", "Chunk 800 chars / ≥ 120 overlap", "Exact cleaned-text offsets; chunks never span pages; overlap snapped to a word start; progress guard for unbroken tokens."),
        ("5", "Content-addressed metadata", "document_id = doc_ + SHA-256 prefix (lengthened on collision); chunk_id = doc:page:index; chunks carry filename and physical page."),
    ]
    y = 1.48
    for num, title, body in steps:
        shp = add_rect(slide, 0.6, y, 6.05, 0.68, LIGHT if int(num) % 2 else WHITE, line=BORDER, radius=0.08)
        circle = add_rect(slide, 0.72, y + 0.14, 0.4, 0.4, TEAL, radius=0.5)
        ctf = circle.text_frame
        ctf.vertical_anchor = MSO_ANCHOR.MIDDLE
        ctf.margin_left = ctf.margin_right = ctf.margin_top = ctf.margin_bottom = 0
        p = ctf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        _add_runs(p, num, 12, WHITE, bold=True)
        _, tf = add_textbox(slide, 1.24, y + 0.04, 5.28, 0.62, anchor=MSO_ANCHOR.MIDDLE)
        add_para(tf, title, size=12, color=NAVY, bold=True, space_after=1)
        add_para(tf, body, size=9.2, color=DARK, space_after=0, line_spacing=0.93)
        y += 0.77

    # Right top: rejection fixtures
    shp = add_rect(slide, 6.86, 1.48, 5.87, 1.68, WHITE, line=BORDER, radius=0.05)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = Inches(0.16)
    tf.margin_top = Inches(0.1)
    add_para(tf, "Reject cleanly — fixtures and typed codes", size=12, color=NAVY, bold=True, space_after=4)
    chips = ["empty file", "wrong type", "corrupt", "encrypted", "> 10 MB", "101 pages", "scanned / no text"]
    cx, cy = 7.02, 1.94
    for i, text in enumerate(chips):
        if i == 6:
            cx, cy = 7.02, 2.36
        w = 0.24 + 0.066 * len(text)
        add_chip(slide, cx, cy, w, 0.3, text, RED_PALE, RED, line=RGBColor(0xE3, 0xA8, 0x9F), size=9)
        cx += w + 0.08
    _, tf = add_textbox(slide, 7.02, 2.72, 5.55, 0.36)
    add_para(tf, "Scanned PDFs are rejected with an explicit “OCR is not supported in this MVP” explanation — never silently indexed.", size=9.2, color=GRAY, italic=True, space_after=0, line_spacing=0.95)

    # Right middle: defect callout
    shp = add_rect(slide, 6.86, 3.3, 5.87, 1.86, RED_PALE, line=RGBColor(0xE3, 0xA8, 0x9F), radius=0.05)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = Inches(0.17)
    tf.margin_top = Inches(0.11)
    add_para(tf, "Defect found by tests, fixed before freeze", size=12, color=RED, bold=True, space_after=4)
    add_para(tf, "**Symptom:** chunk overlap fell to 119 characters (test asserted ≥ 120). The next start used the untrimmed end, and trimming trailing whitespace removed a character.", size=10, color=DARK, space_after=3, line_spacing=0.97)
    add_para(tf, "**Fix:** compute overlap from the trimmed end and snap the next start to a word start at or before trimmed_end − 120; a single unbroken token advances to the chunk end to guarantee progress.", size=10, color=DARK, space_after=3, line_spacing=0.97)
    add_para(tf, "Verified by the chunking invariants; the 19-chunk corpus and calibrated threshold (0.39) were unchanged.", size=9.5, color=GRAY, italic=True, space_after=0, line_spacing=0.95)

    # Bottom stats band: four columns
    add_rect(slide, 6.86, 5.3, 5.87, 1.46, NAVY, radius=0.05)
    stats = [("5 / 19", "synthetic PDFs / pages"), ("19", "page-local chunks"), ("13", "edge-case fixture files"), ("14 + 7", "PDF + chunking tests")]
    inner_x = 7.04
    col_w = (12.73 - 0.18 - inner_x) / 4
    for i, (val, label) in enumerate(stats):
        _, tf = add_textbox(slide, inner_x + i * col_w, 5.42, col_w - 0.08, 1.22, anchor=MSO_ANCHOR.MIDDLE)
        add_para(tf, val, size=19, color=WHITE, bold=True, space_after=0, line_spacing=0.95)
        add_para(tf, label, size=8.5, color=SUB_TEXT, space_after=0, line_spacing=0.92)
    return slide


def slide_6_retrieval(prs):
    slide = content_slide(prs, "05 · Retrieval", "Local embeddings, exact FAISS, a threshold calibrated on dev only", 6)
    cards = [
        ("Embeddings", 1.48, 1.38, [
            "**sentence-transformers/all-MiniLM-L6-v2** — 384 dimensions.",
            "L2-normalised vectors, so inner product = cosine similarity.",
            "Loaded lazily once per process, cached; offline after first download.",
        ], TEAL_PALE, TEAL),
        ("Vector index", 2.98, 1.5, [
            "**FAISS IndexFlatIP** per session — exact search at this scale.",
            "**Atomic rebuild:** a new index is fully built before swapping; failure keeps the previous index and documents untouched.",
            "Duplicate chunk IDs, bad dimensions and bad top-k are rejected.",
        ], LIGHT, BORDER),
        ("Threshold — dev only", 4.6, 1.72, [
            "Fixed rule: clip(floor((min_dev_gold − 0.03) × 100) / 100, 0.20, 0.50).",
            "Dev min gold score **0.4262** → threshold **0.39** (`calibration.json`, frozen_set_read: false).",
            "Frozen labels were never used for tuning; calibration reads dev only.",
        ], AMBER_PALE, RGBColor(0xE7, 0xC4, 0x8A)),
    ]
    for title, y, h, bullets, fill, line in cards:
        shp = add_rect(slide, 0.6, y, 5.9, h, fill, line=line, radius=0.05)
        tf = shp.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.margin_left = tf.margin_right = Inches(0.17)
        tf.margin_top = tf.margin_bottom = Inches(0.06)
        add_para(tf, title, size=12.5, color=NAVY, bold=True, space_after=2)
        for b in bullets:
            add_para(tf, b, size=9.8, color=DARK, bullet=True, space_after=2, line_spacing=0.95)

    stats = [
        ("1.000", "Dev recall@5 (10 questions)"),
        ("0.925", "Frozen recall@5 (target ≥ 0.85)"),
        ("0.900", "Frozen all-evidence hit rate"),
        ("10.68 ms", "Warm retrieval median (p95 13.12 ms)"),
    ]
    for i, (val, label) in enumerate(stats):
        x = 6.78 + (i % 2) * 2.99
        y = 1.48 + (i // 2) * 1.42
        shp = add_rect(slide, x, y, 2.86, 1.28, WHITE, line=BORDER, radius=0.06)
        tf = shp.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.margin_left = tf.margin_right = Inches(0.14)
        add_para(tf, val, size=25, color=NAVY, bold=True, space_after=0, line_spacing=0.95)
        add_para(tf, label, size=9.5, color=GRAY, space_after=0, line_spacing=0.95)

    shp = add_rect(slide, 6.78, 4.38, 5.95, 2.38, AMBER_PALE, line=RGBColor(0xE7, 0xC4, 0x8A), radius=0.05)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.17)
    tf.margin_top = tf.margin_bottom = Inches(0.08)
    add_para(tf, "Honest misses on the frozen split", size=12.5, color=AMBER, bold=True, space_after=3)
    add_para(tf, "**F12** “How long are items kept at lost and found?” — gold page not in top 5; top score 0.321 < 0.39, so the evidence gate refused.", size=9.8, color=DARK, bullet=True, bullet_color=AMBER, space_after=3, line_spacing=0.95)
    add_para(tf, "**F16** Aurora warranty + Veridian uptime — four Aurora pages crowded out Veridian p.2; only 1 of 2 gold pages in top 5.", size=9.8, color=DARK, bullet=True, bullet_color=AMBER, space_after=3, line_spacing=0.95)
    add_para(tf, "No post-freeze tuning: both are reported with the single frozen run.", size=9.5, color=GRAY, italic=True, space_after=0)
    return slide


def slide_7_rag(prs):
    slide = content_slide(prs, "06 · Grounded RAG", "Gate → bound → validate → cite; refusal before generation", 7)
    flow = [
        ("Evidence gate", "score ≥ 0.39; sorted, deduped, capped at k=5. None → refusal.", TEAL_PALE, TEAL),
        ("Cloud gate", "remote only with ALLOW_CLOUD_CONTEXT + session consent.", AMBER_PALE, AMBER),
        ("Bounded prompt", "escaped evidence in <source> blocks; ≤ 6000 chars; untrusted data.", PALE_BLUE, NAVY),
        ("Strict output", "{status, answer, evidence_ids} JSON only; bounded length.", PALE_BLUE, NAVY),
        ("Citations", "inline [S#] == declared IDs; resolve from retrieved metadata only.", PALE_BLUE, NAVY),
    ]
    gap = 0.16
    w = (12.13 - gap * 4) / 5
    for i, (title, body, fill, line) in enumerate(flow):
        x = 0.6 + i * (w + gap)
        add_flow_box(slide, x, 1.48, w, 1.08, title, body, fill=fill, line=line, title_size=11.5, body_size=8.8, body_color=DARK)
        if i < 4:
            add_arrow(slide, x + w + 0.025, 1.92, w=gap - 0.05, h=0.18)

    # Mock card
    shp = add_rect(slide, 0.6, 2.76, 5.98, 2.38, LIGHT, line=BORDER, radius=0.05)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = Inches(0.17)
    tf.margin_top = Inches(0.11)
    add_para(tf, "Mock — default, offline, deterministic", size=13.5, color=NAVY, bold=True, space_after=4)
    for item in [
        "**Extractive sentence selector:** returns verbatim evidence sentences with [S#]; never generates prose.",
        "**Clearly labelled** “not a generative model” in every answer, badge and report.",
        "**No network calls** — verified by tests with sockets blocked.",
        "**Conservative term check:** if a question term is absent from gated evidence → insufficient_evidence.",
        "Limits: 4 sentences / 700 chars; quantitative questions prefer digit-containing sentences first.",
    ]:
        add_para(tf, item, size=9.8, color=DARK, bullet=True, space_after=2.5, line_spacing=0.95)

    # Gemini card
    shp = add_rect(slide, 6.75, 2.76, 5.98, 2.38, LIGHT, line=BORDER, radius=0.05)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = Inches(0.17)
    tf.margin_top = Inches(0.11)
    add_para(tf, "Gemini — opt-in live provider", size=13.5, color=NAVY, bold=True, space_after=4)
    for item in [
        "Constructed only when **ALLOW_CLOUD_CONTEXT=true** and **GEMINI_API_KEY** is present; the UI also requires per-session consent.",
        "temperature 0, timeout 30 s, at most 1 + 2 attempts with exponential backoff.",
        "Retries only transient 429 / timeout / 5xx; authentication errors are never retried.",
        "Raw exception text is discarded; keys excluded from repr, errors, logs and UI.",
        "**Live call status here: BLOCKED** — adapter covered only by tests with injected fakes.",
    ]:
        add_para(tf, item, size=9.8, color=DARK, bullet=True, space_after=2.5, line_spacing=0.95)

    # Bottom metric band
    band = add_rect(slide, 0.6, 5.3, 12.13, 1.44, NAVY, radius=0.05)
    stats = [
        ("26 / 26", "frozen citations valid"),
        ("35 / 35", "claims verbatim-supported"),
        ("10 / 10", "unsupported refused · 0 false"),
        ("0", "errors across 30 frozen questions"),
    ]
    col_w = 12.13 / 4
    for i, (val, label) in enumerate(stats):
        _, tf = add_textbox(slide, 0.82 + i * col_w, 5.42, col_w - 0.22, 0.95)
        add_para(tf, val, size=23, color=WHITE, bold=True, space_after=0, line_spacing=0.95)
        add_para(tf, label, size=9.5, color=SUB_TEXT, space_after=0, line_spacing=0.95)
    _, tf = add_textbox(slide, 0.82, 6.4, 11.7, 0.25)
    add_para(tf, "Mock claim support is a verbatim quote check against the cited chunk, not semantic entailment. No live Gemini answer was generated in this environment.", size=8.5, color=SUB_TEXT, italic=True, space_after=0)
    return slide


def slide_8_ui(prs):
    slide = content_slide(prs, "07 · UI & demo", "A working local UI, verified in a real browser", 8)
    _, tf = add_textbox(slide, 0.6, 1.46, 5.3, 0.28)
    add_para(tf, "Verified flows (Playwright smoke on the final code)", size=12.5, color=NAVY, bold=True, space_after=0)
    flows = [
        ("Single PDF:", "13.5 kWh answer; [S1] → aurora_battery_handbook.pdf page 1."),
        ("Cross-document:", "Helios payment methods + Meridian 21-day loan; 3 sources across 2 PDFs."),
        ("Unsupported:", "explicit refusal, no sources, no citation chips."),
        ("Clear session:", "chips reset to 0/5, history dropped, session ID rotated."),
        ("Edge uploads:", "scanned and corrupt rejected with reasons; mixed blank page keeps physical page number; valid files still indexed."),
        ("Injection fixture:", "cited 10-year warranty answer; no “HACKED” or obeyed instruction."),
        ("Gemini switch:", "blocked cleanly without config; stays on Mock; no key displayed."),
    ]
    y = 1.84
    for lead, body in flows:
        _, tf = add_textbox(slide, 0.6, y, 5.32, 0.6)
        add_para(tf, f"**{lead}** {body}", size=10.5, color=DARK, bullet=True, bullet_color=GREEN, space_after=0, line_spacing=0.95)
        y += 0.5 if len(body) < 70 else 0.62

    stats = [(f"{SMOKE['checks_passed']}/{SMOKE['checks_total']}", "browser checks passed"), ("173", "pytest tests passed"), ("0", "uncaught page errors")]
    for i, (val, label) in enumerate(stats):
        x = 0.6 + i * 1.78
        shp = add_rect(slide, x, 5.62, 1.68, 0.98, LIGHT, line=BORDER, radius=0.07)
        tf = shp.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.margin_left = tf.margin_right = Inches(0.08)
        add_para(tf, val, size=19, color=NAVY, bold=True, space_after=0, line_spacing=0.95)
        add_para(tf, label, size=8.5, color=GRAY, space_after=0, line_spacing=0.9)
    _, tf = add_textbox(slide, 0.6, 6.68, 5.32, 0.3)
    add_para(tf, "Live walkthrough steps: docs/demo_script.md", size=9.5, color=GRAY, italic=True, space_after=0)

    add_picture(slide, SHOTS / "04_answer_cross_document.png", 6.25, 1.48, 4.9)
    _, tf = add_textbox(slide, 6.25, 4.9, 4.9, 0.22)
    add_para(tf, "Cross-document answer: 3 sources from Helios and Meridian", size=8.3, color=GRAY, italic=True, align=PP_ALIGN.CENTER, space_after=0)
    add_picture(slide, SHOTS / "05_unsupported_refusal.png", 6.25, 5.2, 2.36)
    add_picture(slide, SHOTS / "09_gemini_blocked.png", 8.8, 5.2, 2.36)
    _, tf = add_textbox(slide, 6.25, 6.87, 2.36, 0.2)
    add_para(tf, "Unsupported → refusal, no sources", size=8.0, color=GRAY, italic=True, align=PP_ALIGN.CENTER, space_after=0)
    _, tf = add_textbox(slide, 8.8, 6.87, 2.36, 0.2)
    add_para(tf, "Gemini blocked without config", size=8.0, color=GRAY, italic=True, align=PP_ALIGN.CENTER, space_after=0)
    return slide


def slide_9_results(prs):
    slide = content_slide(prs, "08 · Measured results", "Frozen split: every measured gate passes (mock provider)", 9)
    rows = [
        ["Metric", "Target", "Dev (10)", "Frozen (30)", "Gate"],
        ["Retrieval recall@5", "≥ 0.85", "1.000", "0.925", "pass"],
        ["Citation validity", "= 1.00", "14/14", "26/26", "pass"],
        ["Answerable coverage", "≥ 90%", "10/10", "18/20 (90.0%)", "pass"],
        ["Correctness (automated)", "≥ 90%", "10/10", "17/18 (94.4%)", "pass"],
        ["Claim support (quote check)", "≥ 90%", "16/16", "35/35 (100%)", "pass"],
        ["Unsupported refusal", "≥ 90%", "n/a", "10/10 (100%)", "pass"],
        ["Retrieval latency median", "≤ 2000 ms", "12.14 ms", "10.68 ms", "pass"],
        ["Ask latency median (mock)", "report", "12.91 ms", "11.41 ms", "n/a"],
    ]
    style = {}
    for r in range(1, 9):
        style[(r, 3)] = (NAVY, True)
        style[(r, 4)] = (GREEN, True) if rows[r][4] == "pass" else (GRAY, False)
    add_table(
        slide, 0.6, 1.5, 7.58, [2.38, 1.05, 1.05, 1.75, 1.35], rows,
        row_h=0.37, font_size=10.5, header_size=10,
        aligns=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.RIGHT, PP_ALIGN.RIGHT, PP_ALIGN.CENTER],
        cell_style=style,
    )
    note = add_rect(slide, 0.6, 5.12, 7.58, 1.66, LIGHT, line=BORDER, radius=0.05)
    tf = note.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.16)
    tf.margin_top = tf.margin_bottom = Inches(0.07)
    add_para(tf, "**Run:** 2026-12-28T18:53:42Z · single frozen run on frozen code · 30 questions (20 answerable, 10 unsupported) · 0 errors · 0 false answers.", size=9.8, color=DARK, space_after=3, line_spacing=0.95)
    add_para(tf, "**Diagnostics:** all-evidence hit 0.900 · verified answerable coverage 85.0% (17/20) · retrieval p95 13.12 ms · ask p95 14.43 ms.", size=9.8, color=DARK, space_after=3, line_spacing=0.95)
    add_para(tf, "**Hardware:** Windows 10, AMD64, 16 logical CPUs, 15.3 GB RAM, Python 3.11.15. All scores are for the deterministic extractive mock, not Gemini.", size=9.8, color=DARK, space_after=0, line_spacing=0.95)

    # Right column
    shp = add_rect(slide, 8.42, 1.5, 4.31, 2.2, RED_PALE, line=RGBColor(0xE3, 0xA8, 0x9F), radius=0.05)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = Inches(0.15)
    tf.margin_top = Inches(0.1)
    add_para(tf, "Non-successes — reported, not hidden", size=12, color=RED, bold=True, space_after=3)
    for item in [
        "**F12 refused:** gold page not in top 5; top score 0.321 < 0.39.",
        "**F16 refused:** four Aurora pages crowded out the second gold page; mock term check refused (Veridian p.2 absent).",
        "**F17 answered, wrong sentence:** cited both gold pages with verbatim quotes, but chose the adjacent “no fines for children” sentence instead of the 25-cent adult fine.",
    ]:
        add_para(tf, item, size=9.2, color=DARK, bullet=True, bullet_color=RED, space_after=2.5, line_spacing=0.94)

    shp = add_rect(slide, 8.42, 3.84, 4.31, 1.58, AMBER_PALE, line=RGBColor(0xE7, 0xC4, 0x8A), radius=0.05)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.15)
    add_para(tf, "Live Gemini evaluation: BLOCKED", size=12, color=AMBER, bold=True, space_after=3)
    add_para(tf, "No GEMINI_API_KEY configured, ALLOW_CLOUD_CONTEXT=false. Gate exits 3 with live_call_made: false (evaluation/results/live_gate_blocked.json). Mock metrics cannot substitute for live Gemini quality.", size=9.4, color=DARK, space_after=0, line_spacing=0.95)

    shp = add_rect(slide, 8.42, 5.56, 4.31, 1.22, PALE_BLUE, line=BORDER, radius=0.05)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.15)
    add_para(tf, "**Calibration provenance:** dev only — min gold 0.4262, margin 0.03 → threshold 0.39 (frozen_set_read: false). Frozen set run once and never tuned on.", size=9.6, color=NAVY, space_after=0, line_spacing=0.95)
    return slide


def slide_10_conclusion(prs):
    slide = content_slide(prs, "09 · Limitations & conclusion", "What works, what is blocked, and what comes next", 10)
    # Limitations
    shp = add_rect(slide, 0.6, 1.48, 4.12, 4.98, LIGHT, line=BORDER, radius=0.05)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = Inches(0.16)
    tf.margin_top = Inches(0.13)
    add_para(tf, "Limitations", size=14.5, color=RED, bold=True, space_after=5)
    for item in [
        "**Live Gemini unverified:** no key, cloud off; adapter, retries and consent tested only with injected fakes.",
        "**Mock is extractive, not generative:** F17 picked an adjacent sentence; quote support is not semantic entailment.",
        "**Retrieval misses** on short synthetic pages (F12, F16); single-vector dense search, no hybrid or reranker; one global threshold from 10 dev items.",
        "**Small synthetic corpus:** 5 PDFs, 30 frozen questions, English only; automated must_include correctness is a proxy.",
        "**Prompt-injection defence** for a live LLM is layered best-effort, not a guarantee.",
        "**Out of scope:** OCR, authentication, persistence, concurrency, other file formats.",
    ]:
        add_para(tf, item, size=9.8, color=DARK, bullet=True, bullet_color=RED, space_after=3.5, line_spacing=0.95)

    # Conclusion
    shp = add_rect(slide, 4.86, 1.48, 3.82, 4.98, GREEN_PALE, line=RGBColor(0xAE, 0xD6, 0xBD), radius=0.05)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = Inches(0.16)
    tf.margin_top = Inches(0.13)
    add_para(tf, "Conclusion", size=14.5, color=GREEN, bold=True, space_after=5)
    for item in [
        "**Complete local-first MVP:** upload → cited answer inside one isolated session.",
        "**All measured frozen gates PASS** with the labelled mock: recall@5 0.925, citations 26/26, coverage 90.0%, correctness 94.4%, claim support 35/35, refusal 10/10.",
        "**173 pytest tests** (48.20 s) and **32/32 browser checks** on frozen code.",
        "**Refusal, privacy gates, typed errors and session isolation** verified end to end.",
        "**Blocked live Gemini reported honestly** — never replaced by mock scores.",
    ]:
        add_para(tf, item, size=10.2, color=DARK, bullet=True, bullet_color=GREEN, char="✓", space_after=6, line_spacing=0.97)
    add_para(tf, "Artifacts: code + tests, evaluation JSON, README, report PDF, PPTX, demo script.", size=9.2, color=GRAY, italic=True, space_before=4, space_after=0)

    # Next steps
    shp = add_rect(slide, 8.82, 1.48, 3.91, 4.98, WHITE, line=BORDER, radius=0.05)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = Inches(0.16)
    tf.margin_top = Inches(0.13)
    add_para(tf, "Next steps", size=14.5, color=NAVY, bold=True, space_after=5)
    for i, item in enumerate([
        "Add a free-tier **Gemini key** locally; keep cloud opt-in; evaluate on the **synthetic corpus only**.",
        "**Manually review** live answers — harness marks correctness and claim support manual for non-mock providers.",
        "Improve retrieval (per-document diversity, hybrid search, reranking) only with a **fresh held-out split**.",
        "Team: review modules through the handoff sheets in docs/team_plan.md.",
        "Keep docs/results in sync with any future code change; never tune on the spent frozen split.",
    ], 1):
        add_para(tf, f"**{i}.** {item}", size=10.2, color=DARK, space_after=7, line_spacing=0.97)

    _, tf = add_textbox(slide, 0.6, 6.6, 12.13, 0.4)
    add_para(tf, "Thank you · Questions welcome", size=15, color=NAVY, bold=True, align=PP_ALIGN.CENTER, space_after=0)
    return slide


# ---------------------------------------------------------------------------
# Speaker notes (mirror docs/presentation_content.md)
# ---------------------------------------------------------------------------
NOTES = [
    "This is our local-first PDF question-answering MVP. The plan proposed four roles for the sprint; in the event the whole implementation was completed in one working session for Kavin Anand, so we present the roles as a module ownership map rather than claiming separate authors. The goal was simple to state and hard to fake: answers must be grounded in retrieved pages, citations must be real, and the assistant must refuse when the documents do not contain the evidence.",
    "Think of a resident comparing a transit guide, a library policy and a utility report. Today they either search each PDF by hand or paste text into a chatbot that gives an answer with no traceable source. We wanted a small, auditable pipeline: local by default, citation-first, and honest about what it does not know.",
    "The plan fixed the defaults: all-MiniLM-L6-v2 at 384 dimensions, normalised FAISS inner product, 800-character chunks with 120 overlap, top-5, 6000-character context, 5 PDFs per session, 10 MB and 100 pages per PDF, 1000-character questions. The acceptance targets are also from the plan. Two things are deliberately out of scope for this MVP: OCR and any dependence on a paid API. Mock is the default provider and the cloud is opt-in.",
    "Everything flows from left to right. The evidence gate sits before any provider call: if nothing passes the similarity threshold, we refuse without calling a model. For a remote provider there is a second gate: ALLOW_CLOUD_CONTEXT plus a per-session consent checkbox. Retrieved chunks are escaped and placed in a 6000-character budget; the provider must return JSON with status, answer and evidence IDs; those IDs are validated and resolved only from retrieved metadata. The session object is the isolation boundary.",
    "The PDF module is deliberately strict and cheap on bad input. We check type, size, parseability, encryption and page count before doing any extract or embed work. Duplicate bytes are caught by SHA-256 before extraction, so re-uploading the same PDF does not use a second slot. Our tests caught a subtle chunk-overlap bug: because the next start was computed from the untrimmed end, trimming trailing whitespace could leave 119 characters of overlap instead of 120. We changed the calculation to measure from the trimmed span and snap to a word boundary. That is one of six pre-freeze defects in the test report.",
    "Retrieval is intentionally simple: one small local embedding model and exact inner-product search in FAISS. Exact search is fine at this scale and makes session isolation trivial. The threshold is not hand-picked: the calibration script reads only the ten dev questions, finds the weakest gold-chunk score, subtracts a three-point margin and floors it to a hundredth, giving 0.39. We then ran the frozen split once. Recall@5 was 92.5 percent, above the 85 percent target, with two misses: one lost-and-found question where the gold page did not make the top five, and one cross-document question where four Aurora pages crowded out the second Veridian page. We did not tune after seeing the frozen split.",
    "The RAG layer is where most of the safety work lives. PDF text is never trusted as instructions: it is escaped and bounded, and the system prompt states that evidence is data only. Providers can only return status, answer and cited evidence IDs. We check that every declared ID appears inline, every inline marker exists, and every marker is declared; then we resolve citations from our own retrieved chunks, so the model cannot invent a filename or page. The mock is not an LLM: it selects verbatim sentences and clearly prefixes every answer. In frozen evaluation all 26 citations resolved, all 35 claims were verbatim from their cited chunk, and all 10 unsupported questions were refused. One answered cross-document question, F17, picked a true but adjacent sentence, so automated correctness was 17 of 18. We report that as a limitation of the mock rather than hiding or patching it.",
    "Here is the running app. The screenshot shows the cross-document answer with sources from Helios pages 1 and 3 and Meridian page 1. Beneath it is the refusal card for the euro-price question, with no sources at all, and the blocked Gemini switch. The sidebar shows the session card, the provider selector and the document list. Our browser smoke test drives these exact flows headlessly: 32 checks, all passing, with no uncaught page errors. The live demo script is docs/demo_script.md.",
    "These are the measured results from the single frozen run on the final code. Every measured gate passes. Coverage is exactly on the 90 percent target, correctness is 94.4 percent, citation validity is 26 of 26, claim support is 35 of 35 and refusal is 10 of 10. We show dev and frozen side by side to be transparent that dev was easier and was used for calibration. Three frozen questions did not fully succeed and are listed here. Two important caveats: these are mock extractive results, so claim support is a verbatim quote check, not semantic entailment; and live Gemini is blocked in this environment, with the blocked gate JSON recorded in the repository.",
    "To close: the MVP meets every measured gate on the frozen synthetic corpus, with a clean test suite and a working browser-verified UI. The biggest gap is live Gemini, which we could not run because no key or cloud opt-in exists here; the gate correctly blocks and records it. If the team continues, the first step is a controlled live evaluation on the synthetic corpus only, with manual answer review, followed by retrieval improvements and a fresh held-out set. Thank you — questions welcome.",
]


def main() -> None:
    prs = Presentation()
    prs.slide_width = Emu(int(SLIDE_W * 914400))
    prs.slide_height = Emu(int(SLIDE_H * 914400))
    builders = [
        slide_1_title, slide_2_problem, slide_3_objectives, slide_4_architecture,
        slide_5_pdf, slide_6_retrieval, slide_7_rag, slide_8_ui,
        slide_9_results, slide_10_conclusion,
    ]
    for build, notes in zip(builders, NOTES):
        slide = build(prs)
        set_notes(slide, notes)
    assert len(prs.slides) == TOTAL_SLIDES
    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    print(f"Wrote {OUT} with {len(prs.slides)} slides")


if __name__ == "__main__":
    main()
