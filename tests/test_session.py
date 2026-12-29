"""AssistantSession tests: ingestion, limits, isolation, reset, consent and errors."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from src.config import Settings
from src.errors import (
    DocumentValidationError,
    EmbeddingError,
    IDAError,
    ProviderConfigurationError,
    ProviderError,
)
from src.rag.prompts import REFUSAL_MESSAGE
from src.rag.providers import GEMINI_PROVIDER_NAME, MOCK_PROVIDER_NAME, MockLLMProvider
from src.session import AssistantSession
from tests.helpers import FakeEmbedder, RecordingProvider

CORPUS_FILES = [
    "aurora_battery_handbook.pdf",
    "cascade_water_utility_report.pdf",
    "helios_transit_guide.pdf",
    "meridian_library_policy.pdf",
    "veridian_cloud_energy_sla.pdf",
]


def _payload(status: str = "answered", answer: str = "Fact [S1].", ids: list[str] | None = None) -> str:
    return json.dumps(
        {"status": status, "answer": answer, "evidence_ids": ["S1"] if ids is None else ids}
    )


@pytest.fixture()
def session(embedder) -> AssistantSession:
    return AssistantSession(Settings(), embedder=embedder, provider=MockLLMProvider())


@pytest.fixture()
def loaded_corpus(session: AssistantSession, corpus_dir: Path) -> AssistantSession:
    for name in CORPUS_FILES:
        session.add_pdf((corpus_dir / name).read_bytes(), name)
    return session


# ---------------------------------------------------------------------------
# Ingestion
# ---------------------------------------------------------------------------


def test_add_pdf_indexes_and_reports_metadata(session: AssistantSession, corpus_dir: Path) -> None:
    assert not session.has_documents and session.total_chunks == 0
    data = (corpus_dir / "aurora_battery_handbook.pdf").read_bytes()
    result = session.add_pdf(data, "aurora_battery_handbook.pdf")
    assert not result.duplicate
    assert result.meta.filename == "aurora_battery_handbook.pdf"
    assert result.meta.page_count == 4
    assert len(result.chunks) == 4
    assert result.total_chunks == 4
    assert result.ingest_ms >= 0
    assert session.total_chunks == 4
    assert session.has_documents
    assert session.retriever.chunk_count == 4
    assert [m.document_id for m in session.documents] == [result.meta.document_id]
    assert len(session.chunks_for(result.meta.document_id)) == 4
    assert len(session.all_chunks()) == 4


def test_identical_content_is_deduplicated_without_extra_slot(session: AssistantSession, corpus_dir: Path) -> None:
    data = (corpus_dir / "aurora_battery_handbook.pdf").read_bytes()
    first = session.add_pdf(data, "aurora_battery_handbook.pdf")
    again = session.add_pdf(data, "renamed_copy.pdf")
    assert again.duplicate is True
    assert again.meta == first.meta
    assert again.meta.filename == "aurora_battery_handbook.pdf"
    assert again.chunks == []
    assert again.total_chunks == 4
    assert len(session.documents) == 1
    assert session.total_chunks == 4


def test_same_basename_different_content_creates_two_documents(
    session: AssistantSession, fixtures_dir: Path
) -> None:
    data_a = (fixtures_dir / "same_filename_a" / "handbook.pdf").read_bytes()
    data_b = (fixtures_dir / "same_filename_b" / "handbook.pdf").read_bytes()
    a = session.add_pdf(data_a, "handbook.pdf")
    b = session.add_pdf(data_b, "handbook.pdf")
    assert not b.duplicate
    assert a.meta.document_id != b.meta.document_id
    assert a.meta.content_hash != b.meta.content_hash
    assert len(session.documents) == 2
    assert all(m.filename == "handbook.pdf" for m in session.documents)


def test_five_pdf_session_limit(session: AssistantSession, corpus_dir: Path, fixtures_dir: Path) -> None:
    for name in CORPUS_FILES:
        session.add_pdf((corpus_dir / name).read_bytes(), name)
    assert len(session.documents) == 5 and session.total_chunks == 19
    extra = (fixtures_dir / "injection.pdf").read_bytes()
    with pytest.raises(DocumentValidationError) as excinfo:
        session.add_pdf(extra, "injection.pdf")
    assert excinfo.value.code == "session_pdf_limit"
    assert len(session.documents) == 5 and session.total_chunks == 19
    # A duplicate is still detected as a duplicate (does not consume a slot).
    duplicate = session.add_pdf((corpus_dir / CORPUS_FILES[0]).read_bytes(), "copy.pdf")
    assert duplicate.duplicate is True


def test_rejected_uploads_leave_existing_documents_and_index_untouched(
    session: AssistantSession, corpus_dir: Path, fixtures_dir: Path
) -> None:
    first = session.add_pdf((corpus_dir / "aurora_battery_handbook.pdf").read_bytes(), "aurora_battery_handbook.pdf")
    cases = {
        "empty.pdf": "empty_file",
        "corrupt.pdf": "corrupt_pdf",
        "not_a_pdf.pdf": "corrupt_pdf",
        "encrypted.pdf": "encrypted_pdf",
        "oversized.pdf": "file_too_large",
        "too_many_pages.pdf": "too_many_pages",
        "wrong_extension.txt": "invalid_file_type",
        "scanned_no_text.pdf": "no_extractable_text",
    }
    for name, code in cases.items():
        with pytest.raises(IDAError) as excinfo:
            session.add_pdf((fixtures_dir / name).read_bytes(), name)
        assert excinfo.value.code == code, name
        assert len(session.documents) == 1
        assert session.total_chunks == 4
        assert session.retriever.chunk_count == 4
    assert session.documents[0].document_id == first.meta.document_id
    hits = session.retriever.search("usable capacity of the Aurora Home Battery", top_k=5)
    assert hits and hits[0].chunk.filename == "aurora_battery_handbook.pdf"


def test_failed_index_build_does_not_add_document(corpus_dir: Path) -> None:
    embedder = FakeEmbedder()
    session = AssistantSession(Settings(), embedder=embedder, provider=MockLLMProvider())
    first = session.add_pdf((corpus_dir / "aurora_battery_handbook.pdf").read_bytes(), "aurora_battery_handbook.pdf")
    assert len(session.documents) == 1 and session.total_chunks == 4
    embedder.fail = True
    with pytest.raises(EmbeddingError):
        session.add_pdf((corpus_dir / "helios_transit_guide.pdf").read_bytes(), "helios_transit_guide.pdf")
    assert len(session.documents) == 1
    assert session.documents[0].document_id == first.meta.document_id
    assert session.total_chunks == 4
    assert session.retriever.chunk_count == 4
    assert sorted(d.document_id for d in session.documents) == [first.meta.document_id]
    # The session is still usable after the failure.
    embedder.fail = False
    second = session.add_pdf((corpus_dir / "helios_transit_guide.pdf").read_bytes(), "helios_transit_guide.pdf")
    assert not second.duplicate and second.total_chunks == 7


# ---------------------------------------------------------------------------
# Asking questions
# ---------------------------------------------------------------------------


def test_single_document_question_is_answered_with_citations(loaded_corpus: AssistantSession) -> None:
    result = loaded_corpus.ask("What is the usable capacity of the Aurora Home Battery?")
    assert result.status == "answered"
    assert result.error_code is None
    assert "13.5 kWh" in result.answer
    assert result.citations and result.citations[0].filename == "aurora_battery_handbook.pdf"
    assert result.citations[0].page_number == 1
    assert result.citations[0].chunk_id.endswith(":p1:c0")
    assert result.citations[0].excerpt
    assert len(loaded_corpus.history) == 1
    turn = loaded_corpus.history[-1]
    assert turn.question == "What is the usable capacity of the Aurora Home Battery?"
    assert turn.provider_name == MOCK_PROVIDER_NAME
    assert "not a generative model" in turn.provider_label.lower()
    assert turn.retrieved_count == 5
    assert turn.evidence_count >= 1
    assert turn.top_score is not None and turn.top_score >= 0.39
    assert turn.latency_ms > 0


def test_unsupported_question_is_refused_without_citations(loaded_corpus: AssistantSession) -> None:
    # No query terms appear anywhere in the corpus, so the provider refuses too.
    result = loaded_corpus.ask("What is the price of the Aurora Home Battery in euros?")
    assert result.status == "insufficient_evidence"
    assert result.answer == REFUSAL_MESSAGE
    assert result.citations == []
    turn = loaded_corpus.history[-1]
    assert turn.retrieved_count == 5
    assert turn.result.status == "insufficient_evidence"


def test_low_similarity_question_is_refused_by_evidence_gate_without_provider_call(
    embedder, corpus_dir: Path
) -> None:
    provider = RecordingProvider()  # would raise AssertionError if called
    session = AssistantSession(Settings(), embedder=embedder, provider=provider)
    session.add_pdf((corpus_dir / "aurora_battery_handbook.pdf").read_bytes(), "aurora_battery_handbook.pdf")
    result = session.ask("What is the capital of France?")
    assert result.status == "insufficient_evidence"
    assert result.error_code == "insufficient_evidence"
    assert result.answer == REFUSAL_MESSAGE and result.citations == []
    assert provider.calls == []


def test_question_validation_errors_are_recorded_in_history(embedder, corpus_dir: Path) -> None:
    provider = RecordingProvider()
    session = AssistantSession(Settings(), embedder=embedder, provider=provider)
    empty = session.ask("   ")
    assert empty.status == "error" and empty.error_code == "empty_question" and empty.citations == []
    assert session.ask("").error_code == "empty_question"
    too_long = session.ask("x" * 1001)
    assert too_long.status == "error" and too_long.error_code == "question_too_long"
    assert too_long.citations == []
    assert len(session.history) == 3
    assert all(turn.retrieved_count == 0 for turn in session.history)

    # Empty index (valid question) does not call the provider either.
    no_docs = session.ask("What is the warranty?")
    assert no_docs.status == "error" and no_docs.error_code == "empty_index"
    assert session.history[-1].provider_name == "scripted"
    assert provider.calls == []


def test_provider_errors_are_returned_and_recorded(embedder, corpus_dir: Path) -> None:
    provider = RecordingProvider(error=ProviderError("Gemini did not respond in time.", code="provider_timeout"))
    session = AssistantSession(Settings(), embedder=embedder, provider=provider)
    session.add_pdf((corpus_dir / "aurora_battery_handbook.pdf").read_bytes(), "aurora_battery_handbook.pdf")
    result = session.ask("What is the usable capacity of the Aurora Home Battery?")
    assert result.status == "error" and result.error_code == "provider_timeout"
    assert result.citations == []
    assert session.history[-1].result.status == "error"
    # A later question still works with the same provider when it recovers.
    provider.error = None
    provider.responses = [_payload(answer="Fact [S1].", ids=["S1"])]
    recovered = session.ask("What is the usable capacity of the Aurora Home Battery?")
    assert recovered.status == "answered" and len(recovered.citations) == 1


# ---------------------------------------------------------------------------
# Provider configuration, switching and cloud consent
# ---------------------------------------------------------------------------


def test_unconfigured_gemini_starts_with_no_provider_and_can_switch_to_mock(embedder) -> None:
    session = AssistantSession(
        Settings(llm_provider="gemini", allow_cloud_context=False, gemini_api_key=None),
        embedder=embedder,
    )
    assert session.provider is None
    assert session.provider_error and "ALLOW_CLOUD_CONTEXT" in session.provider_error
    assert session.provider_name == "unavailable"
    result = session.ask("Anything?")
    assert result.status == "error" and result.error_code == "provider_not_configured"
    assert result.citations == []

    with pytest.raises(ProviderConfigurationError) as excinfo:
        session.set_provider_mode(GEMINI_PROVIDER_NAME)
    assert excinfo.value.code == "cloud_context_disabled"
    assert session.provider is None

    session.set_provider_mode(MOCK_PROVIDER_NAME)
    assert session.provider is not None and session.provider.name == MOCK_PROVIDER_NAME
    assert session.provider_error is None

    with pytest.raises(ProviderConfigurationError) as excinfo:
        session.set_provider_mode("something-else")
    assert excinfo.value.code == "invalid_provider"
    assert session.provider.name == MOCK_PROVIDER_NAME


def test_configured_gemini_can_be_selected_without_network_call(embedder) -> None:
    session = AssistantSession(
        Settings(
            llm_provider="mock",
            allow_cloud_context=True,
            gemini_api_key="test-fake-key-not-real",
            gemini_model="gemini-test",
        ),
        embedder=embedder,
    )
    assert session.provider_name == MOCK_PROVIDER_NAME
    session.set_provider_mode(GEMINI_PROVIDER_NAME)
    assert session.provider_name == GEMINI_PROVIDER_NAME
    assert "live generative model" in session.provider_display
    session.set_provider_mode(MOCK_PROVIDER_NAME)
    assert session.provider_name == MOCK_PROVIDER_NAME


def test_cloud_provider_requires_both_setting_and_session_consent(embedder, corpus_dir: Path) -> None:
    provider = RecordingProvider(_payload(), name="gemini-fake", requires_cloud_context=True)
    session = AssistantSession(
        Settings(allow_cloud_context=True), embedder=embedder, provider=provider
    )
    session.add_pdf((corpus_dir / "aurora_battery_handbook.pdf").read_bytes(), "aurora_battery_handbook.pdf")
    question = "What is the usable capacity of the Aurora Home Battery?"

    blocked = session.ask(question)
    assert blocked.status == "error" and blocked.error_code == "cloud_context_disabled"
    assert blocked.citations == [] and provider.calls == []

    session.cloud_consent = True
    allowed = session.ask(question)
    assert allowed.status == "answered" and len(provider.calls) == 1
    assert len(allowed.citations) == 1

    # With ALLOW_CLOUD_CONTEXT=false, consent alone is not sufficient.
    no_cloud = AssistantSession(
        Settings(allow_cloud_context=False), embedder=embedder, provider=provider
    )
    no_cloud.add_pdf((corpus_dir / "aurora_battery_handbook.pdf").read_bytes(), "aurora_battery_handbook.pdf")
    no_cloud.cloud_consent = True
    still_blocked = no_cloud.ask(question)
    assert still_blocked.status == "error" and still_blocked.error_code == "cloud_context_disabled"
    assert len(provider.calls) == 1  # unchanged: no new call


# ---------------------------------------------------------------------------
# Isolation and reset
# ---------------------------------------------------------------------------


def test_two_sessions_are_isolated(embedder, corpus_dir: Path) -> None:
    session_a = AssistantSession(Settings(), embedder=embedder, provider=MockLLMProvider())
    session_b = AssistantSession(Settings(), embedder=embedder, provider=MockLLMProvider())
    assert session_a.session_id != session_b.session_id

    session_a.add_pdf((corpus_dir / "aurora_battery_handbook.pdf").read_bytes(), "aurora_battery_handbook.pdf")
    session_b.add_pdf((corpus_dir / "helios_transit_guide.pdf").read_bytes(), "helios_transit_guide.pdf")
    assert [m.filename for m in session_a.documents] == ["aurora_battery_handbook.pdf"]
    assert [m.filename for m in session_b.documents] == ["helios_transit_guide.pdf"]
    assert session_a.total_chunks == 4 and session_b.total_chunks == 3
    assert session_a.retriever.document_ids.isdisjoint(session_b.retriever.document_ids)
    assert session_b.retriever.search("Aurora Home Battery usable capacity", top_k=5)[0].chunk.filename != "aurora_battery_handbook.pdf"

    # Questions are answered only from each session's own documents.
    answer_a = session_a.ask("What is the usable capacity of the Aurora Home Battery?")
    assert answer_a.status == "answered"
    answer_b = session_b.ask("What is the usable capacity of the Aurora Home Battery?")
    assert answer_b.status != "answered" and answer_b.citations == []
    assert len(session_a.history) == 1 and len(session_b.history) == 1

    # Clearing one session leaves the other completely intact.
    b_id = session_b.session_id
    session_a.clear()
    assert not session_a.has_documents and session_a.history == [] and session_a.total_chunks == 0
    assert session_b.session_id == b_id
    assert len(session_b.documents) == 1 and session_b.total_chunks == 3 and len(session_b.history) == 1
    answer_b_again = session_b.ask("What is the one-way fixed route fare on Helios Regional Transit?")
    assert answer_b_again.status == "answered"
    assert answer_b_again.citations[0].filename == "helios_transit_guide.pdf"


def test_clear_resets_documents_history_consent_and_rotates_session_id(loaded_corpus: AssistantSession) -> None:
    session = loaded_corpus
    old_id = session.session_id
    session.ask("What is the usable capacity of the Aurora Home Battery?")
    session.cloud_consent = True
    assert session.has_documents and session.history and session.total_chunks == 19

    session.clear()
    assert session.session_id != old_id and len(session.session_id) == 12
    assert session.documents == []
    assert session.history == []
    assert session.total_chunks == 0
    assert session.all_chunks() == []
    assert session.cloud_consent is False
    assert session.retriever.is_empty
    assert not session.has_documents
    # Nothing from the old session is retrievable.
    result = session.ask("What is the usable capacity of the Aurora Home Battery?")
    assert result.status == "error" and result.error_code == "empty_index"
    assert len(session.history) == 1


def test_clear_allows_reupload_of_same_pdf_without_dedup(embedder, corpus_dir: Path) -> None:
    session = AssistantSession(Settings(), embedder=embedder, provider=MockLLMProvider())
    data = (corpus_dir / "aurora_battery_handbook.pdf").read_bytes()
    session.add_pdf(data, "aurora.pdf")
    session.clear()
    again = session.add_pdf(data, "aurora.pdf")
    assert again.duplicate is False
    assert len(session.documents) == 1 and session.total_chunks == 4


def test_settings_are_respected_for_custom_limits(embedder, corpus_dir: Path) -> None:
    settings = replace(Settings(), max_pdfs_per_session=1, similarity_threshold=0.99)
    session = AssistantSession(settings, embedder=embedder, provider=MockLLMProvider())
    session.add_pdf((corpus_dir / "aurora_battery_handbook.pdf").read_bytes(), "aurora.pdf")
    with pytest.raises(DocumentValidationError) as excinfo:
        session.add_pdf((corpus_dir / "helios_transit_guide.pdf").read_bytes(), "helios.pdf")
    assert excinfo.value.code == "session_pdf_limit"
    assert "maximum of 1 PDFs" in excinfo.value.message
    # An unreachable threshold forces an evidence-gate refusal.
    refused = session.ask("What is the usable capacity of the Aurora Home Battery?")
    assert refused.status == "insufficient_evidence" and refused.error_code == "insufficient_evidence"
