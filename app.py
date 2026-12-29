"""Intelligent Document Assistant — Streamlit entry point.

Run locally from the project root with the project venv:

    .venv\\Scripts\\streamlit run app.py

Each browser session gets its own ``AssistantSession`` (documents, FAISS index,
chat history). The only process-wide shared object is the read-only local
embedding model cache. Default provider is the clearly labelled deterministic
mock; Gemini is optional and requires explicit local configuration + consent.
"""

from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="Intelligent Document Assistant",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)

from src.errors import ConfigError, IDAError, ProviderConfigurationError  # noqa: E402
from src.rag.providers import (  # noqa: E402
    GEMINI_PROVIDER_NAME,
    MOCK_PROVIDER_NAME,
    gemini_availability,
)
from src.session import AssistantSession  # noqa: E402
from src.ui.components import (  # noqa: E402
    esc,
    inject_css,
    render_chat_history,
    render_document_list,
    render_empty_state,
    render_header,
    render_ready_state,
    st_markdown,
)
from src.ui.session import (  # noqa: E402
    SESSION_KEY,
    file_signature,
    get_session,
    get_settings,
    get_ui_state,
    reset_session,
)

MOCK_OPTION = "Mock (extractive, offline)"
GEMINI_OPTION = "Gemini (live)"
PROVIDER_OPTIONS = [MOCK_OPTION, GEMINI_OPTION]

inject_css()

try:
    settings = get_settings()
    session = get_session()
except ConfigError as exc:
    st.title("Intelligent Document Assistant")
    st.error(f"Configuration error: {exc.user_message()}")
    st.info(
        "Fix the environment variables in your project-local .env file (see "
        ".env.example) and reload this page."
    )
    st.stop()

ui = get_ui_state()


def _on_provider_change() -> None:
    """Switch the session provider when the sidebar selection changes."""
    selection = str(st.session_state.get("provider_choice", MOCK_OPTION))
    desired = GEMINI_PROVIDER_NAME if selection.startswith("Gemini") else MOCK_PROVIDER_NAME
    current_session = st.session_state.get(SESSION_KEY)
    ui_state = get_ui_state()
    if not isinstance(current_session, AssistantSession):
        return
    try:
        if current_session.provider is None or desired != current_session.provider_name:
            current_session.set_provider_mode(desired)
        ui_state["provider_switch_error"] = None
    except ProviderConfigurationError as exc:
        ui_state["provider_switch_error"] = exc.user_message()
        active = current_session.provider_name
        st.session_state["provider_choice"] = (
            GEMINI_OPTION if active == GEMINI_PROVIDER_NAME else MOCK_OPTION
        )


# ---------------------------------------------------------------------------
# Sidebar: session, provider, documents
# ---------------------------------------------------------------------------
with st.sidebar:
    st_markdown(
        '<div class="ida-brand"><div class="ida-logo">ID</div><div>'
        '<div class="ida-brand-title">Intelligent Document Assistant</div>'
        '<div class="ida-brand-sub">Local-first PDF question answering</div>'
        "</div></div>"
    )

    # --- Session -----------------------------------------------------------
    st_markdown('<div class="ida-side-title">Session</div>')
    col_info, col_clear = st.columns([1.15, 1])
    with col_info:
        st_markdown(
            '<div class="ida-panel">'
            f'Session <span class="ida-session-id">{esc(session.session_id)}</span><br/>'
            f"{len(session.documents)}/{settings.max_pdfs_per_session} PDFs · "
            f"{session.total_chunks} chunks · {len(session.history)} Q&amp;A"
            "</div>"
        )
    with col_clear:
        if st.button(
            "Clear session",
            use_container_width=True,
            key="clear_session_btn",
            help="Remove documents, vector index and chat history from this session",
        ):
            reset_session()
            st.rerun()

    # --- Provider ----------------------------------------------------------
    st_markdown('<div class="ida-side-title">Answer provider</div>')
    current_mode = (
        session.provider_name
        if session.provider_name in (MOCK_PROVIDER_NAME, GEMINI_PROVIDER_NAME)
        else MOCK_PROVIDER_NAME
    )
    choice = st.selectbox(
        "Answer provider",
        PROVIDER_OPTIONS,
        index=0 if current_mode == MOCK_PROVIDER_NAME else 1,
        key="provider_choice",
        on_change=_on_provider_change,
        label_visibility="collapsed",
    )

    if ui.get("provider_switch_error"):
        st_markdown(
            f'<div class="ida-panel blocked"><b>Provider not switched.</b> '
            f'{esc(ui["provider_switch_error"])}</div>'
        )

    availability = gemini_availability(settings)

    if session.provider is None:
        st_markdown(
            '<div class="ida-panel blocked"><b>BLOCKED — no provider active.</b><br/>'
            f'{esc(session.provider_error or "Check your configuration.")}</div>'
        )
        if st.button("Use Mock mode", use_container_width=True, key="use_mock_btn"):
            session.set_provider_mode(MOCK_PROVIDER_NAME)
            st.session_state["provider_choice"] = MOCK_OPTION
            ui["provider_switch_error"] = None
            st.rerun()
    elif session.provider_name == MOCK_PROVIDER_NAME:
        st_markdown(
            '<div class="ida-panel mock"><b>MOCK MODE ACTIVE.</b> Deterministic extractive '
            "answer engine — <b>not a generative model</b>. It selects sentences from retrieved "
            "evidence only and makes no network calls. Answers are prefixed with a mock label.</div>"
        )
    else:
        if availability["configured"]:
            st_markdown(
                '<div class="ida-panel live-ok"><b>GEMINI LIVE — configured.</b><br/>'
                f'Model: <span class="ida-session-id">{esc(availability["model"])}</span><br/>'
                "API key is present (value never displayed or logged).</div>"
            )
            consent_checked = st.checkbox(
                "I confirm every PDF in this session is public or synthetic and may be "
                "sent to Google Gemini for answering.",
                value=bool(session.cloud_consent),
                key="cloud_consent_cb",
            )
            session.cloud_consent = bool(consent_checked)
            if not session.cloud_consent:
                st_markdown(
                    '<div class="ida-panel info">Cloud consent is required before asking. '
                    "No PDF text is sent until you tick the box. Never upload private documents "
                    "in Gemini mode.</div>"
                )
        else:
            reasons = " ".join(availability["blocked_reasons"])
            st_markdown(
                '<div class="ida-panel blocked"><b>GEMINI LIVE — BLOCKED.</b><br/>'
                f"{esc(reasons)}</div>"
            )

    # --- Documents ---------------------------------------------------------
    st_markdown('<div class="ida-side-title">Documents</div>')
    render_document_list(session)

    uploaded_files = st.file_uploader(
        "Add PDF files",
        type=["pdf"],
        accept_multiple_files=True,
        key=f"uploader_{ui['uploader_nonce']}",
        label_visibility="collapsed",
        help=(
            "Text-based PDFs only. Up to 5 PDFs per session, 10 MB and 100 pages per "
            "file. Encrypted, corrupt and scanned/image-only PDFs are rejected."
        ),
    )

    pending: list[tuple[str, bytes, str]] = []
    if uploaded_files:
        for uploaded in uploaded_files:
            try:
                raw = uploaded.getvalue()
            except Exception:
                continue
            signature = file_signature(uploaded.name, raw)
            if signature not in ui["processed"]:
                pending.append((uploaded.name, raw, signature))
        if pending:
            remaining = max(settings.max_pdfs_per_session - len(session.documents), 0)
            st.caption(
                f"{len(pending)} file(s) ready to add · {remaining} document slot(s) free"
            )
        else:
            st.caption("All files in this batch have already been processed.")

    add_label = f"Add to library ({len(pending)})" if pending else "Add to library"
    if st.button(
        add_label,
        disabled=not pending,
        use_container_width=True,
        key="add_to_library_btn",
    ):
        messages: list[tuple[str, str]] = []
        for name, raw, signature in pending:
            try:
                result = session.add_pdf(raw, name)
            except IDAError as exc:
                messages.append(
                    (
                        "err",
                        f"<b>{esc(name)}</b> — rejected: {esc(exc.user_message())} "
                        f"<span class=\"ida-session-id\">{esc(exc.code)}</span>",
                    )
                )
                ui["processed"][signature] = "rejected"
            except Exception:  # defensive: never show raw exception details
                messages.append(
                    (
                        "err",
                        f"<b>{esc(name)}</b> — indexing failed unexpectedly. The file was "
                        "not added; existing documents are unchanged.",
                    )
                )
                ui["processed"][signature] = "rejected"
            else:
                if result.duplicate:
                    messages.append(
                        (
                            "info",
                            f"<b>{esc(result.meta.filename)}</b> is identical to an already "
                            "indexed PDF — deduplicated, not indexed again.",
                        )
                    )
                    ui["processed"][signature] = "duplicate"
                else:
                    messages.append(
                        (
                            "ok",
                            f"<b>Indexed {esc(result.meta.filename)}</b> — "
                            f"{result.meta.page_count} pages, {len(result.chunks)} chunks "
                            f"({result.ingest_ms:.0f} ms).",
                        )
                    )
                    ui["processed"][signature] = "added"
        ui["messages"] = messages
        # Rerun so the sidebar session card, document list and header all
        # reflect the new index in the same pass (ingest messages persist in
        # the UI state and are rendered after the rerun).
        st.rerun()

    for level, text in ui.get("messages", []):
        st_markdown(f'<div class="ida-panel {esc(level)}">{text}</div>')

    st_markdown(
        '<div class="ida-footer-note"><b>Privacy:</b> documents, vector index and chat live '
        "only in this session and are cleared by <i>Clear session</i>. Mock mode makes no "
        "network calls. Only public or synthetic PDFs may ever be sent when Gemini is enabled. "
        "No claim of forensic erasure is made.</div>"
    )


# ---------------------------------------------------------------------------
# Main area: conversation
# ---------------------------------------------------------------------------
render_header(session)

provider_ready = session.provider is not None
gemini_needs_consent = (
    session.provider_name == GEMINI_PROVIDER_NAME
    and (not settings.allow_cloud_context or not session.cloud_consent)
)
can_ask = session.has_documents and provider_ready and not gemini_needs_consent

if session.history:
    render_chat_history(session)
elif session.has_documents:
    render_ready_state(session)
else:
    render_empty_state()

prompt = st.chat_input(
    "Ask a question about your documents…",
    max_chars=settings.max_question_chars,
    disabled=not can_ask,
    key="chat_input_box",
)
if prompt:
    with st.spinner("Retrieving evidence and generating a cited answer…"):
        session.ask(prompt)
    st.rerun()

if not session.has_documents:
    st.caption("Add at least one text-based PDF in the sidebar to start asking questions.")
elif not provider_ready:
    st.caption("No provider is active. Resolve the configuration warning in the sidebar or switch to Mock mode.")
elif gemini_needs_consent:
    st.caption("Gemini is selected: tick the cloud-consent checkbox in the sidebar to enable asking. Only public or synthetic PDFs may be sent.")
