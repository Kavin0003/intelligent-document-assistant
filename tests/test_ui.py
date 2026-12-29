"""Streamlit UI tests using Streamlit's AppTest (headless, no browser, no network)."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.config import Settings
from src.rag.prompts import REFUSAL_MESSAGE
from src.ui.components import _highlight_answer, _provider_badge_html, _status_badge_html, esc, provider_chip_html
from src.ui.session import SESSION_KEY, SETTINGS_KEY

ROOT = Path(__file__).resolve().parent.parent
APP = str(ROOT / "app.py")
MOCK_OPTION = "Mock (extractive, offline)"
GEMINI_OPTION = "Gemini (live)"


def _new_app(settings: Settings | None = None) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=240)
    if settings is not None:
        at.session_state[SETTINGS_KEY] = settings
    at.run()
    return at


def _body(at: AppTest) -> str:
    return "\n".join(str(m.value) for m in at.markdown)


def _upload_and_add(at: AppTest, name: str, data: bytes) -> None:
    at.file_uploader[0].upload(name, data, "application/pdf").run()
    assert not at.exception, [str(e.value)[:300] for e in at.exception]
    button = at.button(key="add_to_library_btn")
    assert not button.disabled, f"Add button should be enabled for pending upload {name}"
    button.click().run()
    assert not at.exception, [str(e.value)[:300] for e in at.exception]


@pytest.fixture()
def aurora_bytes() -> bytes:
    return (ROOT / "samples" / "synthetic" / "corpus" / "aurora_battery_handbook.pdf").read_bytes()


def test_empty_state_renders_clearly_labelled_defaults(embedder) -> None:
    at = _new_app()
    assert not at.exception
    body = _body(at)
    assert "Start by adding a text-based PDF" in body
    assert "MOCK" in body and "not generative" in body
    assert "0/5 PDFs" in body and "0 indexed chunks" in body
    assert "No documents indexed in this session yet" in body
    assert "Mock mode is the default" in body
    assert at.chat_input[0].disabled is True
    assert at.chat_input[0].placeholder.startswith("Ask a question about your documents")
    assert at.selectbox(key="provider_choice").options == [MOCK_OPTION, GEMINI_OPTION]
    assert at.selectbox(key="provider_choice").value == MOCK_OPTION
    assert at.button(key="add_to_library_btn").disabled is True
    assert at.button(key="clear_session_btn").disabled is False
    assert "MOCK MODE ACTIVE" in body
    assert "not a generative model" in body


def test_upload_ask_refuse_and_clear_flow(embedder, aurora_bytes, fixtures_dir: Path) -> None:
    at = _new_app()

    # --- Upload and index a text PDF ---------------------------------------
    _upload_and_add(at, "aurora_battery_handbook.pdf", aurora_bytes)
    body = _body(at)
    assert "Indexed aurora_battery_handbook.pdf" in body
    assert "4 pages, 4 chunks" in body
    assert "1/5 PDFs" in body and "4 chunks" in body
    assert "aurora_battery_handbook.pdf" in body  # sidebar document list
    assert "document(s) indexed and ready" in body
    assert at.chat_input[0].disabled is False
    session = at.session_state[SESSION_KEY]
    assert len(session.documents) == 1 and session.total_chunks == 4

    # --- Ask a single-document question ------------------------------------
    at.chat_input[0].set_value("What is the usable capacity of the Aurora Home Battery?").run()
    assert not at.exception, [str(e.value)[:300] for e in at.exception]
    body = _body(at)
    assert session.history[-1].result.status == "answered"
    assert "13.5 kWh" in body
    assert "Mock extractive answer (deterministic; not a generative model)" in body
    assert "Sources (1)" in body
    assert "page 1" in body and "chunk " in body
    assert "aurora_battery_handbook.pdf" in body
    assert at.chat_input[0].disabled is False

    # --- Rejected upload leaves existing documents intact ------------------
    corrupt = (fixtures_dir / "corrupt.pdf").read_bytes()
    at.file_uploader[0].upload("corrupt.pdf", corrupt, "application/pdf").run()
    assert not at.exception
    at.button(key="add_to_library_btn").click().run()
    assert not at.exception, [str(e.value)[:300] for e in at.exception]
    body = _body(at)
    assert "corrupt.pdf" in body and "rejected" in body and "corrupt_pdf" in body
    assert len(session.documents) == 1 and session.total_chunks == 4
    assert "1/5 PDFs" in body and "4 chunks" in body

    # --- Unsupported question is refused with no citations -----------------
    at.chat_input[0].set_value("What is the price of the Aurora Home Battery in euros?").run()
    assert not at.exception
    body = _body(at)
    assert len(session.history) == 2
    last = session.history[-1].result
    assert last.status == "insufficient_evidence"
    assert last.answer == REFUSAL_MESSAGE
    assert last.citations == []
    assert REFUSAL_MESSAGE in body
    assert "Insufficient evidence" in body
    assert "No sources are cited" in body

    # --- Clear session resets state in the UI and the session object -------
    old_id = session.session_id
    at.button(key="clear_session_btn").click().run()
    assert not at.exception, [str(e.value)[:300] for e in at.exception]
    cleared = at.session_state[SESSION_KEY]
    body = _body(at)
    assert cleared is session  # same object cleared in place
    assert cleared.session_id != old_id
    assert cleared.documents == [] and cleared.history == [] and cleared.total_chunks == 0
    assert "Start by adding a text-based PDF" in body
    assert "0/5 PDFs" in body and "0 indexed chunks" in body
    assert "13.5 kWh" not in body
    assert REFUSAL_MESSAGE not in body
    assert at.chat_input[0].disabled is True


def test_gemini_selection_is_blocked_without_configuration(embedder, aurora_bytes) -> None:
    at = _new_app()
    _upload_and_add(at, "aurora_battery_handbook.pdf", aurora_bytes)
    session = at.session_state[SESSION_KEY]
    assert session.provider_name == "mock"
    at.selectbox(key="provider_choice").select(GEMINI_OPTION).run()
    assert not at.exception, [str(e.value)[:300] for e in at.exception]
    body = _body(at)
    assert "Provider not switched" in body
    assert "ALLOW_CLOUD_CONTEXT" in body
    assert session.provider_name == "mock"
    assert at.selectbox(key="provider_choice").value == MOCK_OPTION
    assert "MOCK MODE ACTIVE" in body
    assert at.chat_input[0].disabled is False


def test_configured_gemini_requires_explicit_consent_and_never_shows_key(embedder, aurora_bytes) -> None:
    secret = "AIzaSy-FAKE-UI-TEST-KEY-0000000000"
    settings = Settings(
        allow_cloud_context=True, gemini_api_key=secret, gemini_model="gemini-test"
    )
    at = _new_app(settings)
    assert not at.exception
    assert secret not in _body(at)

    at.selectbox(key="provider_choice").select(GEMINI_OPTION).run()
    assert not at.exception, [str(e.value)[:300] for e in at.exception]
    body = _body(at)
    session = at.session_state[SESSION_KEY]
    assert session.provider_name == "gemini"
    assert "GEMINI LIVE" in body and "configured" in body
    assert "gemini-test" in body
    assert secret not in body

    _upload_and_add(at, "aurora_battery_handbook.pdf", aurora_bytes)
    body = _body(at)
    assert session.provider_name == "gemini"  # still selected after rerun
    assert "GEMINI LIVE" in body
    assert secret not in body
    # No consent yet -> asking is disabled; no document text can be sent.
    assert at.chat_input[0].disabled is True
    assert session.cloud_consent is False
    checkbox = at.checkbox(key="cloud_consent_cb")
    assert checkbox.value is False
    assert "Cloud consent is required" in body

    checkbox.check().run()
    assert not at.exception
    body = _body(at)
    assert session.cloud_consent is True
    assert at.chat_input[0].disabled is False
    assert "Cloud consent is required" not in body
    assert secret not in body

    # Unchecking revokes consent and disables asking again.
    at.checkbox(key="cloud_consent_cb").uncheck().run()
    assert not at.exception
    assert session.cloud_consent is False
    assert at.chat_input[0].disabled is True
    # Clear session drops the ticked state as well.
    at.button(key="clear_session_btn").click().run()
    assert not at.exception
    assert session.cloud_consent is False


# ---------------------------------------------------------------------------
# Component escaping / labelling
# ---------------------------------------------------------------------------


def test_esc_and_answer_highlighting_prevent_html_injection() -> None:
    payload = '<script>alert("x")</script> & <b>bold</b>'
    escaped = esc(payload)
    assert "<script>" not in escaped and "&lt;script&gt;" in escaped
    assert esc('a "quote" and \'apostrophe\'') == "a &quot;quote&quot; and &#x27;apostrophe&#x27;"
    assert esc(None) == ""

    rendered = _highlight_answer('Claim with "quotes" & <img src=x onerror=alert(1)> [S1] and [S2].')
    assert "<img" not in rendered
    assert "&lt;img src=x onerror=alert(1)&gt;" in rendered
    assert rendered.count('class="ida-cite"') == 2
    assert "[S1]" in rendered and "[S2]" in rendered

    mock_prefix = "Mock extractive answer (deterministic; not a generative model): "
    with_label = _highlight_answer(mock_prefix + "Fact [S1].")
    assert with_label.startswith('<span class="mock-label">')


def test_provider_and_status_badges_label_mock_answers_distinctly() -> None:
    assert "not generative" in provider_chip_html("mock")
    assert "live provider" in provider_chip_html("gemini")
    assert "Mock (extractive, not generative)" in _provider_badge_html("mock")
    assert "Gemini (live)" in _provider_badge_html("gemini")
    assert "Answered" in _status_badge_html("answered")
    assert "Insufficient evidence" in _status_badge_html("insufficient_evidence")
    assert "Error" in _status_badge_html("error")
    # Status text is escaped in the badge output.
    assert "<script>" not in _status_badge_html("<script>")
