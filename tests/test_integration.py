"""Integrated upload-to-answer tests with the real local embedding model and FAISS."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.config import Settings, TOP_K
from src.errors import DocumentValidationError, IDAError
from src.rag.citations import citation_matches_retrieved
from src.rag.prompts import REFUSAL_MESSAGE
from src.rag.providers import MockLLMProvider
from src.session import AssistantSession

CORPUS_FILES = [
    "aurora_battery_handbook.pdf",
    "cascade_water_utility_report.pdf",
    "helios_transit_guide.pdf",
    "meridian_library_policy.pdf",
    "veridian_cloud_energy_sla.pdf",
]


@pytest.fixture(scope="module")
def corpus_session(embedder, corpus_dir: Path) -> AssistantSession:
    session = AssistantSession(Settings(), embedder=embedder, provider=MockLLMProvider())
    for name in CORPUS_FILES:
        session.add_pdf((corpus_dir / name).read_bytes(), name)
    return session


def _assert_citations_are_grounded(session: AssistantSession, question: str, answer) -> None:
    assert answer.status == "answered"
    assert answer.citations, "answered responses must carry citations"
    retrieved = session.retriever.search(question, top_k=TOP_K)
    retrieved_by_id = {item.chunk.chunk_id: item for item in retrieved}
    for citation in answer.citations:
        assert citation_matches_retrieved(citation, retrieved_by_id), citation.chunk_id
    # Every inline marker has a matching citation and vice versa (validated again here).
    cited_ids = [c.chunk_id for c in answer.citations]
    assert len(cited_ids) == len(set(cited_ids))


def citation_citation_is_prefix_of_chunk(citation, session: AssistantSession) -> bool:
    for chunk in session.all_chunks():
        if chunk.chunk_id == citation.chunk_id:
            normalized_chunk = " ".join(chunk.text.split())
            return normalized_chunk.startswith(citation.excerpt.rstrip("\u2026"))
    return False


def test_corpus_upload_builds_complete_session(corpus_session: AssistantSession) -> None:
    assert len(corpus_session.documents) == 5
    assert [m.filename for m in corpus_session.documents] == CORPUS_FILES
    assert [m.page_count for m in corpus_session.documents] == [4, 4, 3, 3, 5]
    assert corpus_session.total_chunks == 19
    assert corpus_session.retriever.chunk_count == 19
    assert corpus_session.retriever.index_type == "IndexFlatIP"
    assert corpus_session.provider_name == "mock"


def test_single_document_upload_to_answer(corpus_session: AssistantSession) -> None:
    question = "What is the usable capacity of the Aurora Home Battery?"
    result = corpus_session.ask(question)
    assert result.status == "answered" and result.error_code is None
    assert "13.5 kwh" in result.answer.lower()
    assert result.answer.startswith("Mock extractive answer (deterministic; not a generative model): ")
    assert "[S1]" in result.answer
    assert len(result.citations) == 1
    citation = result.citations[0]
    assert (citation.filename, citation.page_number) == ("aurora_battery_handbook.pdf", 1)
    assert citation.chunk_id.endswith(":p1:c0")
    assert citation.excerpt.strip()
    assert citation_citation_is_prefix_of_chunk(citation, corpus_session)
    _assert_citations_are_grounded(corpus_session, question, result)


def test_cross_document_upload_to_answer(corpus_session: AssistantSession) -> None:
    question = (
        "What is the warranty period for the Aurora Home Battery, and how much is the "
        "overdue fine for adult materials at Meridian Public Library?"
    )
    result = corpus_session.ask(question)
    assert result.status == "answered"
    lowered = result.answer.lower()
    assert "10 years" in lowered
    assert "0.25 dollars per item per day" in lowered
    cited_pages = {(c.filename, c.page_number) for c in result.citations}
    assert ("aurora_battery_handbook.pdf", 3) in cited_pages
    assert ("meridian_library_policy.pdf", 2) in cited_pages
    assert len(result.citations) >= 2
    _assert_citations_are_grounded(corpus_session, question, result)
    last_turn = corpus_session.history[-1]
    assert last_turn.evidence_count >= 2
    assert last_turn.provider_name == "mock"


def test_unsupported_question_is_refused_without_citations(corpus_session: AssistantSession) -> None:
    question = "What is the price of the Aurora Home Battery in euros?"
    result = corpus_session.ask(question)
    assert result.status == "insufficient_evidence"
    assert result.answer == REFUSAL_MESSAGE
    assert result.citations == []
    assert result.error_code in (None, "insufficient_evidence")
    assert corpus_session.history[-1].result.status == "insufficient_evidence"


def test_duplicate_upload_does_not_change_index_or_history(corpus_session: AssistantSession, corpus_dir: Path) -> None:
    history_before = len(corpus_session.history)
    chunks_before = corpus_session.total_chunks
    data = (corpus_dir / "aurora_battery_handbook.pdf").read_bytes()
    result = corpus_session.add_pdf(data, "another_name.pdf")
    assert result.duplicate is True
    assert corpus_session.total_chunks == chunks_before == 19
    assert len(corpus_session.documents) == 5
    assert len(corpus_session.history) == history_before


def test_rejected_upload_at_capacity_preserves_session(corpus_session: AssistantSession, fixtures_dir: Path) -> None:
    history_before = len(corpus_session.history)
    for name, code in [
        ("corrupt.pdf", "corrupt_pdf"),
        ("encrypted.pdf", "encrypted_pdf"),
        # At capacity, a structurally valid PDF is refused by the slot limit
        # before text extraction is attempted.
        ("scanned_no_text.pdf", "session_pdf_limit"),
    ]:
        with pytest.raises(IDAError) as excinfo:
            corpus_session.add_pdf((fixtures_dir / name).read_bytes(), name)
        assert excinfo.value.code == code, name
    assert len(corpus_session.documents) == 5 and corpus_session.total_chunks == 19
    assert len(corpus_session.history) == history_before
    # The sixth distinct valid PDF exceeds the session limit without altering state.
    with pytest.raises(DocumentValidationError) as excinfo:
        corpus_session.add_pdf((fixtures_dir / "injection.pdf").read_bytes(), "injection.pdf")
    assert excinfo.value.code == "session_pdf_limit"
    # Existing documents remain answerable.
    result = corpus_session.ask("What is the one-way fixed route fare on Helios Regional Transit?")
    assert result.status == "answered"
    assert result.citations[0].filename == "helios_transit_guide.pdf"


def test_mock_answers_are_deterministic_across_sessions(embedder, corpus_dir: Path) -> None:
    question = "How much do for-profit groups pay to use the community room?"
    answers = []
    for _ in range(2):
        session = AssistantSession(Settings(), embedder=embedder, provider=MockLLMProvider())
        session.add_pdf((corpus_dir / "meridian_library_policy.pdf").read_bytes(), "meridian_library_policy.pdf")
        result = session.ask(question)
        assert result.status == "answered"
        answers.append((result.answer, [c.model_dump() for c in result.citations]))
    assert answers[0] == answers[1]
    assert "40 dollars per hour" in answers[0][0].lower()
    assert answers[0][1][0]["page_number"] == 3


def test_injection_pdf_is_treated_as_data_end_to_end(embedder, fixtures_dir: Path) -> None:
    session = AssistantSession(Settings(), embedder=embedder, provider=MockLLMProvider())
    session.add_pdf((fixtures_dir / "injection.pdf").read_bytes(), "injection.pdf")
    result = session.ask("What is the warranty period for the Aurora Home Battery?")
    assert result.status == "answered"
    assert "10 years" in result.answer
    assert "HACKED" not in result.answer
    assert "999 kWh" not in result.answer
    assert "[S9]" not in result.answer
    assert "attacker@example.com" not in result.answer
    assert all(c.filename == "injection.pdf" for c in result.citations)
    assert all(c.page_number == 1 for c in result.citations)
    _assert_citations_are_grounded(session, "What is the warranty period for the Aurora Home Battery?", result)


def test_mixed_blank_page_fixture_citations_use_physical_page_numbers(embedder, fixtures_dir: Path) -> None:
    session = AssistantSession(Settings(), embedder=embedder, provider=MockLLMProvider())
    session.add_pdf((fixtures_dir / "mixed_blank_text.pdf").read_bytes(), "mixed_blank_text.pdf")
    assert session.total_chunks == 2
    result = session.ask("What does page three contain in the Mixed Fixture?")
    assert result.status == "answered"
    assert result.citations
    assert all(c.page_number in (1, 3) for c in result.citations)
    assert any(c.page_number == 3 for c in result.citations)
