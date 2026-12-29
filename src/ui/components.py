"""Presentational HTML/CSS helpers for the Streamlit UI.

All dynamic content (questions, answers, filenames, excerpts, provider text) is
HTML-escaped before being embedded with ``unsafe_allow_html=True``.
"""

from __future__ import annotations

import html
import re
from typing import Any

from src.rag.citations import extract_citation_markers
from src.rag.prompts import REFUSAL_MESSAGE
from src.session import AssistantSession, ChatTurn

_CITE_RE = re.compile(r"\[S(\d+)\]")
_EMPTY_MESSAGE = "The uploaded file is empty (0 bytes)."

CSS = """
<style>
:root {
  --ida-ink: #15212e;
  --ida-muted: #5b6b7d;
  --ida-line: #dde5ee;
  --ida-soft: #f5f8fb;
  --ida-blue: #1f4e79;
  --ida-blue-soft: #e8f0f8;
  --ida-green: #1c6b45;
  --ida-green-soft: #e7f4ec;
  --ida-amber: #8a5a00;
  --ida-amber-soft: #fdf3dd;
  --ida-red: #9e2a2b;
  --ida-red-soft: #fbeaea;
}
.block-container { padding-top: 1.6rem; padding-bottom: 7rem; max-width: 1180px; }
section[data-testid="stSidebar"] { background: #f7f9fc; border-right: 1px solid var(--ida-line); }
section[data-testid="stSidebar"] .block-container { padding-top: 1.2rem; }

.ida-brand { display:flex; align-items:center; gap:10px; margin-bottom: 4px; }
.ida-logo { width:34px; height:34px; border-radius:9px; background: var(--ida-blue); color:#fff;
  display:flex; align-items:center; justify-content:center; font-weight:700; font-size:15px; letter-spacing:.5px; }
.ida-brand-title { font-size: 17px; font-weight: 700; color: var(--ida-ink); line-height:1.15; }
.ida-brand-sub { font-size: 11.5px; color: var(--ida-muted); }

.ida-header { border: 1px solid var(--ida-line); border-radius: 14px; padding: 20px 24px 18px 24px;
  background: linear-gradient(135deg, #ffffff 0%, #f2f7fc 100%); margin-bottom: 14px; }
.ida-header h1 { font-size: 27px; line-height: 1.2; margin: 0 0 6px 0; color: var(--ida-ink); font-weight: 750; padding: 0; }
.ida-header p { margin: 0; color: var(--ida-muted); font-size: 14.5px; max-width: 760px; }
.ida-chips { display:flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; }
.ida-chip { display:inline-flex; align-items:center; gap:6px; padding: 4px 10px; border-radius: 999px;
  font-size: 12px; font-weight: 600; border: 1px solid var(--ida-line); background: #fff; color: var(--ida-ink); }
.ida-chip.mock { background: var(--ida-amber-soft); border-color: #efd9a7; color: var(--ida-amber); }
.ida-chip.live { background: var(--ida-green-soft); border-color: #bfe0cc; color: var(--ida-green); }
.ida-chip.neutral { background: #fff; }
.ida-chip .dot { width:7px; height:7px; border-radius:50%; background: currentColor; display:inline-block; }

.ida-empty { border: 1px dashed #c7d5e4; border-radius: 14px; padding: 26px 26px 20px 26px; background: #fbfdff; }
.ida-empty h3 { margin: 0 0 6px 0; font-size: 18px; color: var(--ida-ink); }
.ida-empty p { color: var(--ida-muted); font-size: 14px; margin: 0 0 12px 0; }
.ida-steps { display:grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 12px; margin: 14px 0 16px 0; }
.ida-step { background:#fff; border:1px solid var(--ida-line); border-radius: 11px; padding: 14px 15px; }
.ida-step .num { width: 24px; height: 24px; border-radius: 50%; background: var(--ida-blue-soft); color: var(--ida-blue);
  font-weight: 700; font-size: 12px; display:flex; align-items:center; justify-content:center; margin-bottom: 8px; }
.ida-step b { display:block; font-size: 13.5px; color: var(--ida-ink); margin-bottom: 3px; }
.ida-step span { font-size: 12.5px; color: var(--ida-muted); line-height: 1.45; }
.ida-note-list { margin: 8px 0 0 0; padding-left: 18px; color: var(--ida-muted); font-size: 13px; }
.ida-note-list li { margin-bottom: 3px; }

section[data-testid="stChatMessage"] { padding: 0.35rem 0; }
.ida-question { font-size: 15px; font-weight: 600; color: var(--ida-ink); }

.ida-card { border: 1px solid var(--ida-line); border-radius: 13px; background: #fff; padding: 16px 18px 14px 18px; margin-top: 2px; }
.ida-card.status-insufficient { border-left: 4px solid #d99a1f; }
.ida-card.status-error { border-left: 4px solid #c0453f; }
.ida-card.status-answered { border-left: 4px solid #2f8a5b; }
.ida-card-top { display:flex; flex-wrap: wrap; gap: 8px; align-items:center; margin-bottom: 10px; }
.ida-badge { display:inline-flex; align-items:center; padding: 3px 9px; border-radius: 6px; font-size: 11px; font-weight: 700;
  letter-spacing: .35px; text-transform: uppercase; }
.ida-badge.answered { background: var(--ida-green-soft); color: var(--ida-green); }
.ida-badge.insufficient { background: var(--ida-amber-soft); color: var(--ida-amber); }
.ida-badge.error { background: var(--ida-red-soft); color: var(--ida-red); }
.ida-badge.provider-mock { background: #eef1f5; color: #3b4a5c; border: 1px solid #d7dfe8; }
.ida-badge.provider-live { background: var(--ida-green-soft); color: var(--ida-green); border: 1px solid #bfe0cc; }
.ida-badge.provider-other { background: var(--ida-blue-soft); color: var(--ida-blue); }
.ida-answer { font-size: 15px; line-height: 1.62; color: var(--ida-ink); margin: 2px 0 10px 0; }
.ida-answer .mock-label { color: #7a5a12; font-weight: 650; }
.ida-cite { display:inline-block; background: var(--ida-blue-soft); color: var(--ida-blue); border-radius: 5px; padding: 0 5px;
  font-size: 11.5px; font-weight: 700; vertical-align: 1px; margin: 0 1px; }
.ida-sources { margin-top: 10px; border-top: 1px solid var(--ida-line); padding-top: 10px; }
.ida-sources-title { font-size: 11.5px; font-weight: 700; letter-spacing: .5px; text-transform: uppercase; color: var(--ida-muted); margin-bottom: 7px; }
.ida-source { border: 1px solid var(--ida-line); border-radius: 9px; background: var(--ida-soft); padding: 9px 11px; margin-bottom: 7px; }
.ida-source-head { display:flex; flex-wrap: wrap; gap: 7px; align-items:center; font-size: 12.5px; margin-bottom: 4px; }
.ida-source-tag { background: var(--ida-blue); color: #fff; border-radius: 5px; padding: 1px 6px; font-weight: 700; font-size: 11px; }
.ida-source-file { font-weight: 650; color: var(--ida-ink); }
.ida-source-meta { color: var(--ida-muted); font-size: 11.5px; }
.ida-source-excerpt { font-size: 12.5px; color: #3a4858; line-height: 1.5; }
.ida-meta { margin-top: 9px; font-size: 11.5px; color: var(--ida-muted); display:flex; flex-wrap: wrap; gap: 10px; }
.ida-hint { font-size: 12.5px; color: var(--ida-muted); margin-top: 6px; }
.ida-session-id { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11.5px;
  background: #eef2f7; padding: 1px 6px; border-radius: 5px; color: #3d4c5e; }
.ida-doc { border: 1px solid var(--ida-line); border-radius: 9px; padding: 8px 10px; margin-bottom: 6px; background: #fff; }
.ida-doc-name { font-size: 12.5px; font-weight: 650; color: var(--ida-ink); word-break: break-all; }
.ida-doc-meta { font-size: 11px; color: var(--ida-muted); margin-top: 2px; }
.ida-side-title { font-size: 12px; font-weight: 700; letter-spacing: .45px; text-transform: uppercase; color: #44546a; margin: 14px 0 6px 0; }
.ida-panel { border: 1px solid var(--ida-line); border-radius: 10px; padding: 10px 12px; background: #fff; font-size: 12.5px; color: #334255; line-height: 1.5; }
.ida-panel.mock { background: #fff9ec; border-color: #f0dfb5; }
.ida-panel.live-ok { background: var(--ida-green-soft); border-color: #bfe0cc; }
.ida-panel.blocked { background: var(--ida-red-soft); border-color: #ecc4c2; }
.ida-panel.ok { background: var(--ida-green-soft); border-color: #bfe0cc; color: #1c5a3c; margin-bottom: 6px; }
.ida-panel.info { background: var(--ida-blue-soft); border-color: #c7d9ec; color: #234a70; margin-bottom: 6px; }
.ida-panel.err { background: var(--ida-red-soft); border-color: #ecc4c2; color: #7f2223; margin-bottom: 6px; }
.ida-panel b { color: inherit; }
.ida-ready { border: 1px solid var(--ida-line); border-radius: 14px; padding: 22px 24px; background: #fff; }
.ida-ready h3 { margin: 0 0 6px 0; font-size: 18px; color: var(--ida-ink); }
.ida-ready p { color: var(--ida-muted); font-size: 14px; margin: 0 0 10px 0; }
.ida-examples { margin: 8px 0 0 0; padding-left: 18px; color: #33465a; font-size: 13.5px; line-height: 1.6; }
.ida-examples li { margin-bottom: 3px; }
.ida-footer-note { font-size: 11.5px; color: var(--ida-muted); line-height: 1.5; margin-top: 10px; }
</style>
"""


def esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def inject_css() -> None:
    st_markdown(CSS)


def st_markdown(body: str, **kwargs: Any) -> None:
    import streamlit as st

    st.markdown(body, unsafe_allow_html=True, **kwargs)


def provider_chip_html(provider_name: str) -> str:
    if provider_name == "mock":
        return '<span class="ida-chip mock"><span class="dot"></span>MOCK · extractive, not generative</span>'
    if provider_name == "gemini":
        return '<span class="ida-chip live"><span class="dot"></span>GEMINI · live provider</span>'
    return f'<span class="ida-chip neutral"><span class="dot"></span>{esc(provider_name.upper())} provider</span>'


def render_header(session: AssistantSession) -> None:
    chunks = session.total_chunks
    docs = len(session.documents)
    max_docs = session.settings.max_pdfs_per_session
    html_block = f"""
<div class="ida-header">
  <h1>Intelligent Document Assistant</h1>
  <p>Ask natural-language questions across multiple PDFs. Every answer is grounded in retrieved
  evidence with page-level citations, and the assistant refuses when the documents do not contain
  enough evidence.</p>
  <div class="ida-chips">
    {provider_chip_html(session.provider_name)}
    <span class="ida-chip neutral">{docs}/{max_docs} PDFs</span>
    <span class="ida-chip neutral">{chunks} indexed chunks</span>
    <span class="ida-chip neutral">Session <span class="ida-session-id">{esc(session.session_id)}</span></span>
  </div>
</div>"""
    st_markdown(html_block)


def render_empty_state() -> None:
    html_block = """
<div class="ida-empty">
  <h3>Start by adding a text-based PDF</h3>
  <p>Nothing is indexed in this session yet. Follow the three steps below, then ask a question.</p>
  <div class="ida-steps">
    <div class="ida-step"><div class="num">1</div><b>Upload PDFs</b><span>Use the sidebar to add up to 5 PDFs per session. Each file must be 10 MB or smaller and at most 100 pages.</span></div>
    <div class="ida-step"><div class="num">2</div><b>Local indexing</b><span>Text is extracted per page, cleaned, chunked (800 characters, 120 overlap) and embedded locally with all-MiniLM-L6-v2.</span></div>
    <div class="ida-step"><div class="num">3</div><b>Ask with evidence</b><span>Top-5 chunks are retrieved, filtered by an evidence gate, and only then sent to the selected provider. Citations map to real pages.</span></div>
  </div>
  <ul class="ida-note-list">
    <li><b>Mock mode is the default</b>: a deterministic extractive answer engine, clearly labelled, not a generative model. No document text leaves your machine.</li>
    <li><b>Scanned / image-only PDFs are rejected</b> with an explanation; OCR is out of scope for this MVP.</li>
    <li><b>Gemini (live)</b> is optional and off by default. It requires local configuration plus explicit consent, and only public or synthetic PDFs may be sent.</li>
    <li>Try the bundled synthetic corpus in <code>samples/synthetic/corpus/</code> to explore the app without private data.</li>
  </ul>
</div>"""
    st_markdown(html_block)


def render_ready_state(session: AssistantSession) -> None:
    docs = len(session.documents)
    html_block = f"""
<div class="ida-ready">
  <h3>{docs} document(s) indexed and ready</h3>
  <p>Ask a question in the box below. Answers are generated only when retrieved evidence passes
  the similarity gate; otherwise the assistant refuses with an explicit insufficient-evidence message.</p>
  <p><b>Example questions</b> (written for the bundled synthetic corpus):</p>
  <ul class="ida-examples">
    <li>What is the usable capacity of the Aurora Home Battery?</li>
    <li>How many contaminants did the Cascade Valley Water District test for in 2025?</li>
    <li>How can riders pay on Helios Regional Transit, and what is the loan period at Meridian Public Library?</li>
    <li>What is the price of the Aurora Home Battery H1 in euros? <i>(not in the documents — should be refused)</i></li>
  </ul>
</div>"""
    st_markdown(html_block)


def _highlight_answer(answer: str) -> str:
    """Escape an answer and wrap its [S#] markers in citation chips."""
    escaped = html.escape(answer or "", quote=True)
    with_chips = _CITE_RE.sub(
        lambda m: f'<span class="ida-cite">[S{int(m.group(1))}]</span>', escaped
    )
    # Visually emphasise the clearly-labelled mock prefix when present.
    mock_prefix = "Mock extractive answer (deterministic; not a generative model): "
    escaped_prefix = html.escape(mock_prefix, quote=True)
    if with_chips.startswith(escaped_prefix):
        with_chips = (
            f'<span class="mock-label">{escaped_prefix}</span>'
            + with_chips[len(escaped_prefix) :]
        )
    return with_chips.replace("\n", "<br/>")


def _provider_badge_html(provider_name: str) -> str:
    if provider_name == "mock":
        return '<span class="ida-badge provider-mock">Provider: Mock (extractive, not generative)</span>'
    if provider_name == "gemini":
        return '<span class="ida-badge provider-live">Provider: Gemini (live)</span>'
    return f'<span class="ida-badge provider-other">Provider: {esc(provider_name)}</span>'


def _status_badge_html(status: str) -> str:
    labels = {
        "answered": ("answered", "Answered"),
        "insufficient_evidence": ("insufficient", "Insufficient evidence"),
        "error": ("error", "Error"),
    }
    css_class, text = labels.get(status, ("error", status))
    return f'<span class="ida-badge {css_class}">{esc(text)}</span>'


def render_answer_card(turn: ChatTurn) -> None:
    result = turn.result
    status = result.status
    card_class = {
        "answered": "status-answered",
        "insufficient_evidence": "status-insufficient",
        "error": "status-error",
    }.get(status, "status-error")

    parts: list[str] = [f'<div class="ida-card {card_class}">']
    parts.append('<div class="ida-card-top">')
    parts.append(_status_badge_html(status))
    parts.append(_provider_badge_html(turn.provider_name))
    if status == "error" and result.error_code:
        parts.append(
            f'<span class="ida-badge error">Code: {esc(result.error_code)}</span>'
        )
    parts.append("</div>")

    # Answer text
    parts.append(f'<div class="ida-answer">{_highlight_answer(result.answer)}</div>')

    # Citations / sources
    if status == "answered" and result.citations:
        markers = extract_citation_markers(result.answer)
        parts.append('<div class="ida-sources">')
        parts.append(
            f'<div class="ida-sources-title">Sources ({len(result.citations)}) — resolved from retrieved chunk metadata</div>'
        )
        for index, citation in enumerate(result.citations):
            marker = markers[index] if index < len(markers) else f"S{index + 1}"
            parts.append(
                '<div class="ida-source">'
                f'<div class="ida-source-head"><span class="ida-source-tag">[{esc(marker)}]</span>'
                f'<span class="ida-source-file">{esc(citation.filename)}</span>'
                f'<span class="ida-source-meta">page {int(citation.page_number)}</span>'
                f'<span class="ida-source-meta">chunk {esc(citation.chunk_id)}</span></div>'
                f'<div class="ida-source-excerpt">{esc(citation.excerpt)}</div>'
                "</div>"
            )
        parts.append("</div>")
    elif status == "insufficient_evidence":
        parts.append(
            '<div class="ida-hint">No sources are cited because no document evidence was used '
            "to make a claim. Try rephrasing, or upload a PDF that contains the information.</div>"
        )
    elif status == "error":
        parts.append(
            '<div class="ida-hint">No answer was produced and no citation was emitted. '
            "The session and its documents remain available.</div>"
        )

    # Retrieval / latency metadata
    top_score = f"{turn.top_score:.3f}" if turn.top_score is not None else "n/a"
    meta_bits = [
        f"Retrieved {turn.retrieved_count} candidate chunk(s)",
        f"passed evidence gate: {turn.evidence_count}",
        f"top similarity: {top_score}",
        f"latency: {turn.latency_ms:.0f} ms",
    ]
    if status == "answered" and result.answer == REFUSAL_MESSAGE:  # pragma: no cover
        meta_bits.append("refusal")
    parts.append(f'<div class="ida-meta">{" · ".join(esc(b) for b in meta_bits)}</div>')
    parts.append("</div>")
    st_markdown("".join(parts))


def render_chat_history(session: AssistantSession) -> None:
    import streamlit as st

    for turn in session.history:
        with st.chat_message("user"):
            st_markdown(f'<div class="ida-question">{esc(turn.question)}</div>')
        with st.chat_message("assistant"):
            render_answer_card(turn)


def render_document_list(session: AssistantSession) -> None:
    if not session.documents:
        st_markdown(
            '<div class="ida-doc"><div class="ida-doc-meta">No documents indexed in this session yet.</div></div>'
        )
        return
    for meta in session.documents:
        chunk_count = len(session.chunks_for(meta.document_id))
        st_markdown(
            '<div class="ida-doc">'
            f'<div class="ida-doc-name">{esc(meta.filename)}</div>'
            f'<div class="ida-doc-meta">{meta.page_count} pages · {chunk_count} chunks · '
            f'ID <span class="ida-session-id">{esc(meta.document_id)}</span></div>'
            "</div>"
        )


__all__ = [
    "CSS",
    "esc",
    "inject_css",
    "provider_chip_html",
    "render_answer_card",
    "render_chat_history",
    "render_document_list",
    "render_empty_state",
    "render_header",
    "render_ready_state",
]
