"""Shared typed data contracts for the Intelligent Document Assistant.

These models are the single source of truth shared by document processing,
retrieval, the RAG pipeline and the Streamlit UI. Field names and types follow
the architecture contract in ``PROJECT_PLAN.md``.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _StrictModel(BaseModel):
    """Base model that rejects unexpected extra fields."""

    model_config = ConfigDict(extra="forbid")


class DocumentMeta(_StrictModel):
    """Metadata for one validated, deduplicated PDF document."""

    document_id: str = Field(min_length=1)
    filename: str = Field(min_length=1)
    page_count: int = Field(ge=1)
    content_hash: str = Field(min_length=1)


class PageText(_StrictModel):
    """Cleaned text of a single physical page (one-based page number)."""

    document_id: str = Field(min_length=1)
    page_number: int = Field(ge=1)
    text: str


class Chunk(_StrictModel):
    """A page-local chunk of cleaned text with character offsets."""

    chunk_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    filename: str = Field(min_length=1)
    page_number: int = Field(ge=1)
    text: str = Field(min_length=1)
    start_offset: int = Field(ge=0)
    end_offset: int = Field(ge=1)


class RetrievedChunk(_StrictModel):
    """A chunk returned by similarity search together with its cosine score."""

    chunk: Chunk
    score: float


class Citation(_StrictModel):
    """A citation resolved strictly from retrieved page/chunk metadata."""

    chunk_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    filename: str = Field(min_length=1)
    page_number: int = Field(ge=1)
    excerpt: str


class AnswerResult(_StrictModel):
    """Final, validated answer returned by the RAG pipeline to the UI."""

    status: Literal["answered", "insufficient_evidence", "error"]
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    error_code: str | None = None


__all__ = [
    "AnswerResult",
    "Chunk",
    "Citation",
    "DocumentMeta",
    "PageText",
    "RetrievedChunk",
]
