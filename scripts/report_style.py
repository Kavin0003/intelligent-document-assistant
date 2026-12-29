"""Shared layout, palette, styles and data for the project report builder.

Used by ``scripts/build_report.py`` and the ``report_part*.py`` modules.
All numbers come from the recorded artefacts in ``evaluation/results/`` and
``docs/screenshots/ui_smoke_results.json``; nothing here runs an evaluation.
"""

from __future__ import annotations

import json
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    KeepTogether,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    XPreformatted,
)
from reportlab.platypus.flowables import HRFlowable

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "docs" / "screenshots"
RESULTS = ROOT / "evaluation" / "results"
OUT = ROOT / "docs" / "project_report.pdf"

PAGE_W, PAGE_H = A4
MARGIN = 0.75 * inch
CONTENT_W = PAGE_W - 2 * MARGIN

# --- Palette -----------------------------------------------------------------
NAVY = colors.HexColor("#1F4E79")
DEEP_NAVY = colors.HexColor("#163A5C")
PANEL_NAVY = colors.HexColor("#245A8A")
PANEL_LINE = colors.HexColor("#3E6E99")
DARK = colors.HexColor("#1C2430")
GRAY = colors.HexColor("#55677A")
LIGHT_GRAY = colors.HexColor("#8A99A8")
TEAL = colors.HexColor("#12705F")
TEAL_BRIGHT = colors.HexColor("#2A9D8F")
MINT = colors.HexColor("#8FD3C8")
TEAL_PALE = colors.HexColor("#E6F4F1")
AMBER = colors.HexColor("#9A5B0B")
AMBER_PALE = colors.HexColor("#FFF5E3")
AMBER_LINE = colors.HexColor("#E7C48A")
RED = colors.HexColor("#A93225")
RED_PALE = colors.HexColor("#FCECEA")
RED_LINE = colors.HexColor("#E3A89F")
GREEN = colors.HexColor("#1B7F4B")
GREEN_PALE = colors.HexColor("#E8F5EC")
GREEN_LINE = colors.HexColor("#AED6BD")
WHITE = colors.HexColor("#FFFFFF")
PALE_BLUE = colors.HexColor("#E8F0F8")
LIGHT = colors.HexColor("#F2F6FA")
BORDER = colors.HexColor("#D5DEE7")
SUB_TEXT = colors.HexColor("#CFE0EE")

# --- Data (read-only) --------------------------------------------------------
DEV = json.loads((RESULTS / "latest_dev_mock.json").read_text(encoding="utf-8"))
FROZEN = json.loads((RESULTS / "latest_frozen_mock.json").read_text(encoding="utf-8"))
CALIB = json.loads((RESULTS / "calibration.json").read_text(encoding="utf-8"))
SMOKE = json.loads((SHOTS / "ui_smoke_results.json").read_text(encoding="utf-8"))
BLOCKED = json.loads((RESULTS / "live_gate_blocked.json").read_text(encoding="utf-8"))

# Guard rails: the report may only state what the artefacts record.
assert DEV["overall_pass_measured_gates"] is True
assert FROZEN["overall_pass_measured_gates"] is True
assert DEV["run"]["provider_mode_effective"] == "mock"
assert FROZEN["run"]["provider_mode_effective"] == "mock"
assert FROZEN["run"]["timestamp_utc"] == "2026-12-28T18:53:42+00:00"
assert DEV["run"]["timestamp_utc"] == "2026-12-28T18:49:18+00:00"
assert CALIB["calibrated_threshold"] == 0.39 and CALIB["frozen_set_read"] is False
assert CALIB["min_dev_gold_score"] == 0.4262 and CALIB["n_dev_questions"] == 10
assert SMOKE["all_passed"] is True and SMOKE["checks_total"] == 32 == SMOKE["checks_passed"]
assert BLOCKED["live_gate"]["live_call_made"] is False
assert BLOCKED["live_gate"]["status"] == "blocked"
assert FROZEN["metrics"]["emitted_citations"] == 26 == FROZEN["metrics"]["valid_citations"]
assert FROZEN["metrics"]["claims_supported"] == 35 == FROZEN["metrics"]["claims_checked"]
assert FROZEN["metrics"]["unsupported_refused"] == 10
assert FROZEN["metrics"]["n_errors"] == 0 and FROZEN["metrics"]["unsupported_false_answers"] == 0
assert FROZEN["metrics"]["retrieval_recall_at_5"] == 0.925
assert abs(FROZEN["metrics"]["answerable_coverage"] - 0.9) < 1e-9
assert abs(FROZEN["metrics"]["answer_correctness_rate"] - 17 / 18) < 1e-9
assert DEV["metrics"]["retrieval_recall_at_5"] == 1.0
assert DEV["metrics"]["n_questions"] == 10 and FROZEN["metrics"]["n_questions"] == 30
assert len(FROZEN["results"]) == 30 and len(DEV["results"]) == 10

F = FROZEN["metrics"]
D = DEV["metrics"]
FQ = {r["id"]: r for r in FROZEN["results"]}
ENV = FROZEN["environment"]
HW = ENV["hardware"]
PKG = ENV["packages"]
CFG = FROZEN["configuration"]

ABBR = {
    "aurora_battery_handbook.pdf": "aurora",
    "cascade_water_utility_report.pdf": "cascade",
    "helios_transit_guide.pdf": "helios",
    "meridian_library_policy.pdf": "meridian",
    "veridian_cloud_energy_sla.pdf": "veridian",
}

# --- Text helpers ------------------------------------------------------------
_REPL = {
    "\u2265": ">=",
    "\u2264": "<=",
    "\u2192": "->",
    "\u2190": "<-",
    "\u2713": "OK",
    "\u2212": "-",
    "\u2013": "-",
    "\u2014": "-",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u00d7": "x",
    "\u2248": "~",
    "\u2026": "...",
    "\u00b7": "-",
    "\u00a0": " ",
}


def clean(text) -> str:
    """Normalise characters to WinAnsi-safe ASCII equivalents."""
    text = str(text)
    for bad, good in _REPL.items():
        text = text.replace(bad, good)
    return text


def esc(text) -> str:
    return xml_escape(clean(text))


# --- Paragraph styles --------------------------------------------------------
def _ps(name: str, **kw) -> ParagraphStyle:
    base = dict(fontName="Helvetica", fontSize=9.8, leading=13.6, textColor=DARK)
    base.update(kw)
    return ParagraphStyle(name, **base)


S = {
    "Body": _ps("Body", fontSize=9.9, leading=14.1, alignment=TA_JUSTIFY, spaceAfter=5.2),
    "BodyLeft": _ps("BodyLeft", fontSize=9.9, leading=14.1, alignment=TA_LEFT, spaceAfter=5.2),
    "Lead": _ps("Lead", fontSize=10.4, leading=15.0, alignment=TA_LEFT, textColor=NAVY, spaceAfter=7),
    "H1": _ps("H1", fontName="Helvetica-Bold", fontSize=17, leading=21, textColor=NAVY, spaceBefore=2, spaceAfter=1),
    "H2": _ps("H2", fontName="Helvetica-Bold", fontSize=11.6, leading=15, textColor=TEAL, spaceBefore=8, spaceAfter=3),
    "H3": _ps("H3", fontName="Helvetica-Bold", fontSize=9.9, leading=13, textColor=NAVY, spaceBefore=5, spaceAfter=1.5),
    "Bullet": _ps("Bullet", fontSize=9.7, leading=13.4, leftIndent=13, bulletIndent=1, alignment=TA_LEFT, spaceAfter=2.4),
    "BulletBox": _ps("BulletBox", fontSize=9.0, leading=12.3, leftIndent=12, bulletIndent=1, alignment=TA_LEFT, spaceAfter=2.0),
    "BoxText": _ps("BoxText", fontSize=9.1, leading=12.6, alignment=TA_LEFT, spaceAfter=2.5),
    "BoxTextSmall": _ps("BoxTextSmall", fontSize=8.6, leading=11.8, alignment=TA_LEFT, spaceAfter=2.0),
    "BoxTitle": _ps("BoxTitle", fontName="Helvetica-Bold", fontSize=9.8, leading=12.8, textColor=NAVY, spaceAfter=3),
    "FigCap": _ps("FigCap", fontSize=8.1, leading=10.8, textColor=GRAY, alignment=TA_CENTER, spaceBefore=3, spaceAfter=7),
    "FigCapSmall": _ps("FigCapSmall", fontSize=7.4, leading=9.6, textColor=GRAY, alignment=TA_CENTER, spaceBefore=2),
    "TCap": _ps("TCap", fontSize=8.0, leading=10.6, textColor=GRAY, alignment=TA_LEFT, spaceBefore=3, spaceAfter=9),
    "Code": _ps("Code", fontName="Courier", fontSize=7.6, leading=10.2, textColor=DARK),
    "Ref": _ps("Ref", fontSize=8.5, leading=11.6, leftIndent=21, firstLineIndent=-21, alignment=TA_LEFT, spaceAfter=3.6),
    "CoverKicker": _ps("CoverKicker", fontName="Helvetica-Bold", fontSize=9.6, leading=12, textColor=MINT),
    "CoverTitle": _ps("CoverTitle", fontName="Helvetica-Bold", fontSize=41, leading=45, textColor=WHITE),
    "CoverSub": _ps("CoverSub", fontSize=14.8, leading=20, textColor=SUB_TEXT),
    "CoverSmall": _ps("CoverSmall", fontSize=7.8, leading=10.4, textColor=SUB_TEXT),
    "CoverPanelTitle": _ps("CoverPanelTitle", fontName="Helvetica-Bold", fontSize=8.4, leading=11, textColor=MINT, spaceAfter=2.5),
    "CoverPanelBody": _ps("CoverPanelBody", fontSize=9.0, leading=12.2, textColor=WHITE, spaceAfter=1.5),
    "CoverKpiVal": _ps("CoverKpiVal", fontName="Helvetica-Bold", fontSize=19, leading=21, textColor=NAVY, spaceAfter=0),
    "CoverKpiLab": _ps("CoverKpiLab", fontSize=7.4, leading=9.4, textColor=GRAY),
}


# --- Flowable helpers --------------------------------------------------------
def P(text: str, style: str = "Body") -> Paragraph:
    """Paragraph that allows reportlab markup in ``text``."""
    return Paragraph(clean(text), S[style])


def bullets(items, style: str = "Bullet"):
    return [Paragraph(clean(item), S[style], bulletText="\u2022") for item in items]


def h1(title: str, num: str | None = None):
    label = f"{num}. {title}" if num else title
    hr = HRFlowable(width="100%", thickness=1.25, color=TEAL, spaceBefore=1, spaceAfter=8)
    hr.keepWithNext = 1
    return [Spacer(1, 11), Paragraph(clean(label), S["H1"]), hr]


def h2(title: str):
    return Paragraph(clean(title), S["H2"])


def h3(title: str):
    return Paragraph(clean(title), S["H3"])


def cell(text, size=8.3, color=DARK, bold=False, align="left", leading=None) -> Paragraph:
    st = ParagraphStyle(
        "cell",
        fontName="Helvetica-Bold" if bold else "Helvetica",
        fontSize=size,
        leading=leading or size * 1.28,
        textColor=color,
        alignment={"left": TA_LEFT, "center": TA_CENTER, "right": TA_RIGHT}[align],
    )
    return Paragraph(esc(text), st)


def rc(text, color=GREEN, bold=True, size=7.5, align="left") -> Paragraph:
    """Coloured table cell with plain text."""
    return cell(text, size=size, color=color, bold=bold, align=align)


def table(
    data,
    col_fracs,
    font_size=8.3,
    col_aligns=None,
    header=True,
    header_bg=NAVY,
    pad_v=3.1,
    pad_h=5.0,
    first_col_bold=False,
    extra=None,
    zebra=True,
    leading=None,
):
    ncols = len(col_fracs)
    col_aligns = col_aligns or ["left"] * ncols
    widths = [CONTENT_W * f / sum(col_fracs) for f in col_fracs]
    rows = []
    for r, row in enumerate(data):
        out = []
        for c, val in enumerate(row):
            if isinstance(val, str):
                if header and r == 0:
                    out.append(cell(val, size=font_size, color=WHITE, bold=True, align=col_aligns[c], leading=leading))
                else:
                    out.append(cell(val, size=font_size, bold=bool(first_col_bold and c == 0), align=col_aligns[c], leading=leading))
            else:
                out.append(val)
        rows.append(out)
    t = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    cmds = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), pad_v),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad_v),
        ("LEFTPADDING", (0, 0), (-1, -1), pad_h),
        ("RIGHTPADDING", (0, 0), (-1, -1), pad_h),
        ("LINEBELOW", (0, 0), (-1, -1), 0.35, BORDER),
        ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
    ]
    if header:
        cmds += [
            ("BACKGROUND", (0, 0), (-1, 0), header_bg),
            ("LINEBELOW", (0, 0), (-1, 0), 0.8, header_bg),
        ]
    if zebra:
        start = 1 if header else 0
        for r in range(start, len(data)):
            cmds.append(("BACKGROUND", (0, r), (-1, r), WHITE if (r - start) % 2 == 0 else LIGHT))
    else:
        start = 1 if header else 0
        for r in range(start, len(data)):
            cmds.append(("BACKGROUND", (0, r), (-1, r), WHITE))
    if extra:
        cmds += extra
    t.setStyle(TableStyle(cmds))
    t.hAlign = "LEFT"
    return t


def tcap(text: str) -> Paragraph:
    """Table caption (placed below the table)."""
    return Paragraph(clean(text), S["TCap"])


def callout(title: str | None, flowables, bg=LIGHT, border=BORDER, title_color=NAVY, width=None, pad=8.0):
    parts = []
    if title:
        st = ParagraphStyle(
            "boxtitle",
            fontName="Helvetica-Bold",
            fontSize=9.8,
            leading=12.6,
            textColor=title_color,
            spaceAfter=3,
        )
        parts.append(Paragraph(clean(title), st))
    parts.extend(flowables)
    t = Table([[parts]], colWidths=[width or CONTENT_W], splitByRow=1, repeatRows=0)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("BOX", (0, 0), (-1, -1), 0.7, border),
                ("LEFTPADDING", (0, 0), (-1, -1), pad + 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), pad + 2),
                ("TOPPADDING", (0, 0), (-1, -1), pad - 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), pad - 1),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return t


def code_block(text: str, size: float = 7.6):
    st = ParagraphStyle("codeblock", parent=S["Code"], fontSize=size, leading=size * 1.34)
    xp = XPreformatted(esc(text.strip("\n")), st)
    t = Table([[xp]], colWidths=[CONTENT_W])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return t


def figure(filename: str, caption: str, width: float = 5.35 * inch):
    path = SHOTS / filename
    iw, ih = PILImage.open(path).size
    img = Image(str(path), width=width, height=width * ih / iw)
    img.hAlign = "CENTER"
    side = max((CONTENT_W - width) / 2.0, 0)
    cap_style = ParagraphStyle(
        "FigCapNarrow",
        parent=S["FigCap"],
        leftIndent=side,
        rightIndent=side,
    )
    cap = Paragraph(clean(caption), cap_style)
    return KeepTogether([Spacer(1, 2), img, cap, Spacer(1, 5)])


def figure_pair(f1: str, cap1: str, f2: str, cap2: str, gap: float = 10):
    w = (CONTENT_W - gap) / 2

    def cellfig(filename, cap):
        path = SHOTS / filename
        iw, ih = PILImage.open(path).size
        img = Image(str(path), width=w, height=w * ih / iw)
        img.hAlign = "CENTER"
        return [img, Paragraph(clean(cap), S["FigCapSmall"])]

    t = Table([[cellfig(f1, cap1), "", cellfig(f2, cap2)]], colWidths=[w, gap, w])
    t.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return KeepTogether([Spacer(1, 4), t, Spacer(1, 7)])


def kpi_strip(items, bg=WHITE, val_color=NAVY, lab_color=GRAY):
    """Horizontal strip of KPI cards inside a single table."""
    cells = []
    for value, label in items:
        cells.append(
            [
                Paragraph(clean(value), ParagraphStyle("kv", fontName="Helvetica-Bold", fontSize=15.5, leading=17.5, textColor=val_color)),
                Spacer(1, 1),
                Paragraph(esc(label), ParagraphStyle("kl", fontName="Helvetica", fontSize=7.2, leading=9.2, textColor=lab_color)),
            ]
        )
    t = Table([cells], colWidths=[CONTENT_W / len(items)] * len(items))
    cmds = [
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]
    for i in range(1, len(items)):
        cmds.append(("LINEBEFORE", (i, 0), (i, 0), 0.5, BORDER))
    t.setStyle(TableStyle(cmds))
    return t


def fmt_pct(x: float) -> str:
    return f"{x * 100:.1f}%"


# Short alias used by the report_part* modules.
para = P
