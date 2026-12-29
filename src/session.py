"""Pure-Python per-session orchestrator (no Streamlit dependency).

One ``AssistantSession`` owns its documents, chunks, FAISS index, provider and
chat history. Nothing is shared between sessions except the read-only
embedding model cache. The Streamlit layer keeps one instance per browser
session and calls ``clear()`` on reset.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field, replace

from src.config import Settings
from src.document_processing import (
    content_sha256,
    process_pdf,
    sanitize_filename,
    validate_pdf,
)
from src.errors import (
    DocumentValidationError,
    IDAError,
    ProviderConfigurationError,
)
from src.rag.pipeline import generate_answer
from src.rag.providers import (
    GEMINI_PROVIDER_NAME,
    LLMProvider,
    MOCK_PROVIDER_NAME,
    MockLLMProvider,
    create_provider,
    provider_label,
)
from src.retrieval.embeddings import EmbeddingModel
from src.retrieval.vector_store import DocumentRetriever
from src.schemas import AnswerResult, Chunk, DocumentMeta


@dataclass
class IngestResult:
    """Outcome of adding one PDF to a session."""

    meta: DocumentMeta
    chunks: list[Chunk] = field(default_factory=list)
    duplicate: bool = False
    total_chunks: int = 0
    ingest_ms: float = 0.0


@dataclass
class ChatTurn:
    """One question/answer exchange stored in session history."""

    question: str
    result: AnswerResult
    provider_name: str
    provider_label: str
    retrieved_count: int = 0
    evidence_count: int = 0
    top_score: float | None = None
    latency_ms: float = 0.0


def _new_session_id() -> str:
    return uuid.uuid4().hex[:12]


class AssistantSession:
    """Upload-to-answer orchestration for a single isolated session."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        embedder: EmbeddingModel | None = None,
        provider: LLMProvider | None = None,
        session_id: str | None = None,
    ) -> None:
        self.settings = settings or Settings.from_env()
        self.session_id = session_id or _new_session_id()
        self._embedder = embedder
        self.retriever = DocumentRetriever(
            embedder, default_top_k=self.settings.top_k
        )
        self.provider: LLMProvider | None = None
        self.provider_error: str | None = None
        if provider is not None:
            self.provider = provider
        else:
            try:
                self.provider = create_provider(self.settings)
            except ProviderConfigurationError as exc:
                self.provider_error = exc.message
        self.documents: list[DocumentMeta] = []
        self._chunks_by_document: dict[str, list[Chunk]] = {}
        self._document_by_hash: dict[str, DocumentMeta] = {}
        self._used_document_ids: dict[str, str] = {}
        self.history: list[ChatTurn] = []
        self.cloud_consent: bool = False

    # --- Introspection -------------------------------------------------------
    @property
    def total_chunks(self) -> int:
        return sum(len(chunks) for chunks in self._chunks_by_document.values())

    @property
    def has_documents(self) -> bool:
        return bool(self.documents) and not self.retriever.is_empty

    @property
    def provider_name(self) -> str:
        return self.provider.name if self.provider is not None else "unavailable"

    @property
    def provider_display(self) -> str:
        if self.provider is None:
            return "Provider unavailable"
        return provider_label(self.provider)

    def chunks_for(self, document_id: str) -> list[Chunk]:
        return list(self._chunks_by_document.get(document_id, []))

    def all_chunks(self) -> list[Chunk]:
        return [
            chunk for chunks in self._chunks_by_document.values() for chunk in chunks
        ]

    # --- Provider management -------------------------------------------------
    def set_provider_mode(self, mode: str) -> None:
        """Switch provider at runtime; raises ProviderConfigurationError if blocked."""
        normalized = (mode or "").strip().lower()
        if normalized == MOCK_PROVIDER_NAME:
            self.provider = MockLLMProvider()
            self.provider_error = None
            return
        if normalized == GEMINI_PROVIDER_NAME:
            candidate = create_provider(replace(self.settings, llm_provider="gemini"))
            self.provider = candidate
            self.provider_error = None
            return
        raise ProviderConfigurationError(
            f"Unknown provider mode '{mode}'.", code="invalid_provider"
        )

    # --- Ingestion -----------------------------------------------------------
    def add_pdf(self, data: bytes, filename: str) -> IngestResult:
        """Validate, deduplicate, process and index one PDF.

        Invalid or failing uploads leave previously indexed documents and the
        existing vector index untouched. Identical content (same SHA-256) is
        deduplicated without consuming another PDF slot.
        """
        started = time.perf_counter()
        clean_name = sanitize_filename(filename)
        if not clean_name:
            raise DocumentValidationError(
                "Please choose a PDF file to upload.", code="invalid_file_type"
            )
        # Cheap validation first so invalid uploads never touch session state.
        validate_pdf(
            data,
            clean_name,
            max_bytes=self.settings.max_pdf_bytes,
            max_pages=self.settings.max_pdf_pages,
        )
        content_hash = content_sha256(bytes(data))
        existing = self._document_by_hash.get(content_hash)
        if existing is not None:
            return IngestResult(
                meta=existing,
                chunks=[],
                duplicate=True,
                total_chunks=self.retriever.chunk_count,
                ingest_ms=(time.perf_counter() - started) * 1000.0,
            )
        if len(self.documents) >= self.settings.max_pdfs_per_session:
            raise DocumentValidationError(
                f"This session already holds the maximum of "
                f"{self.settings.max_pdfs_per_session} PDFs. Clear the session to "
                "add different documents.",
                code="session_pdf_limit",
            )

        meta, new_chunks = process_pdf(
            bytes(data),
            clean_name,
            settings=self.settings,
            used_document_ids=self._used_document_ids,
        )

        # Build the replacement index BEFORE mutating session state. If
        # embedding/indexing fails, the previous index remains active.
        candidate_chunks = self.all_chunks() + new_chunks
        self.retriever.build_index(candidate_chunks)

        self.documents.append(meta)
        self._chunks_by_document[meta.document_id] = new_chunks
        self._document_by_hash[content_hash] = meta
        self._used_document_ids[meta.document_id] = content_hash
        return IngestResult(
            meta=meta,
            chunks=new_chunks,
            duplicate=False,
            total_chunks=self.retriever.chunk_count,
            ingest_ms=(time.perf_counter() - started) * 1000.0,
        )

    # --- Question answering --------------------------------------------------
    def ask(self, question: str) -> AnswerResult:
        """Answer one question against this session's index and record history."""
        started = time.perf_counter()
        cfg = self.settings
        raw_question = question if isinstance(question, str) else ""
        clean_question = raw_question.strip()
        retrieved = []
        gated = []
        result: AnswerResult

        if not clean_question:
            result = AnswerResult(
                status="error",
                answer="Please enter a question.",
                citations=[],
                error_code="empty_question",
            )
        elif len(clean_question) > cfg.max_question_chars:
            result = AnswerResult(
                status="error",
                answer=(
                    f"Your question is too long ({len(clean_question)} characters). "
                    f"The limit is {cfg.max_question_chars} characters."
                ),
                citations=[],
                error_code="question_too_long",
            )
        elif self.provider is None:
            result = AnswerResult(
                status="error",
                answer=(
                    self.provider_error
                    or "No language model provider is available. Check your "
                    "configuration or switch to Mock mode."
                ),
                citations=[],
                error_code="provider_not_configured",
            )
        elif self.retriever.is_empty:
            result = AnswerResult(
                status="error",
                answer=(
                    "No documents are indexed in this session yet. Upload at least "
                    "one text-based PDF first."
                ),
                citations=[],
                error_code="empty_index",
            )
        else:
            try:
                retrieved = self.retriever.search(clean_question, top_k=cfg.top_k)
            except IDAError as exc:
                retrieved = []
                result = AnswerResult(
                    status="error",
                    answer=exc.user_message(),
                    citations=[],
                    error_code=exc.code,
                )
            except Exception:
                retrieved = []
                result = AnswerResult(
                    status="error",
                    answer="Retrieval failed. Please try again.",
                    citations=[],
                    error_code="retrieval_error",
                )
            else:
                gated = [
                    item
                    for item in retrieved
                    if item.score >= cfg.similarity_threshold
                ]
                result = generate_answer(
                    clean_question,
                    retrieved,
                    self.provider,
                    settings=cfg,
                    cloud_consent=self.cloud_consent,
                )

        latency_ms = (time.perf_counter() - started) * 1000.0
        self.history.append(
            ChatTurn(
                question=clean_question,
                result=result,
                provider_name=self.provider_name,
                provider_label=self.provider_display,
                retrieved_count=len(retrieved),
                evidence_count=len(gated),
                top_score=retrieved[0].score if retrieved else None,
                latency_ms=latency_ms,
            )
        )
        return result

    # --- Reset ---------------------------------------------------------------
    def clear(self) -> None:
        """Remove documents, index and chat references; rotate the session ID.

        This drops application references so nothing is retrievable or shown
        again. It is not a claim of forensic erasure of memory or logs.
        """
        self.retriever.clear()
        self.documents.clear()
        self._chunks_by_document.clear()
        self._document_by_hash.clear()
        self._used_document_ids.clear()
        self.history.clear()
        self.cloud_consent = False
        self.session_id = _new_session_id()


__all__ = ["AssistantSession", "ChatTurn", "IngestResult"]
