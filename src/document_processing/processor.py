"""End-to-end PDF ingestion: validate -> extract -> chunk -> typed outputs."""

from __future__ import annotations

import hashlib
from typing import Mapping

from src.config import MAX_PDF_BYTES, MAX_PDF_PAGES, Settings
from src.document_processing.chunker import chunk_pages
from src.document_processing.extractor import extract_pages
from src.document_processing.validator import sanitize_filename, validate_pdf
from src.errors import DocumentProcessingError
from src.schemas import Chunk, DocumentMeta

_DOCUMENT_ID_PREFIX = "doc_"
_INITIAL_ID_HEX_LENGTH = 16
_ID_HEX_STEP = 8


def content_sha256(data: bytes) -> str:
    """Full SHA-256 hex digest used as the document's content hash."""
    return hashlib.sha256(data).hexdigest()


def assign_document_id(
    content_hash: str, used_document_ids: Mapping[str, str] | None = None
) -> str:
    """Derive a content-addressed document ID and resolve prefix collisions.

    ``used_document_ids`` maps already-issued document IDs to their content
    hashes. If the short hash prefix is taken by a *different* content hash, the
    prefix is lengthened until it is unique. Identical content hashes may share
    an ID (deduplication is handled by the session layer).
    """
    used = used_document_ids or {}
    length = _INITIAL_ID_HEX_LENGTH
    while length <= len(content_hash):
        candidate = f"{_DOCUMENT_ID_PREFIX}{content_hash[:length]}"
        existing_hash = used.get(candidate)
        if existing_hash is None or existing_hash == content_hash:
            return candidate
        length += _ID_HEX_STEP
    raise DocumentProcessingError(
        "Could not assign a collision-free document identifier.",
        code="document_id_collision",
    )


def process_pdf(
    data: bytes,
    filename: str,
    *,
    settings: Settings | None = None,
    used_document_ids: Mapping[str, str] | None = None,
) -> tuple[DocumentMeta, list[Chunk]]:
    """Validate, extract, clean and chunk a single PDF entirely in memory.

    Returns ``(DocumentMeta, list[Chunk])``. Raises ``DocumentValidationError``
    for rejected files and ``DocumentProcessingError`` for unreadable or
    text-less (e.g. scanned/image-only) PDFs. OCR is intentionally unsupported.
    """
    cfg = settings or Settings()
    clean_name = sanitize_filename(filename)

    validate_pdf(
        data,
        filename,
        max_bytes=cfg.max_pdf_bytes if settings is not None else MAX_PDF_BYTES,
        max_pages=cfg.max_pdf_pages if settings is not None else MAX_PDF_PAGES,
    )

    content_hash = content_sha256(bytes(data))
    document_id = assign_document_id(content_hash, used_document_ids)
    pages = extract_pages(bytes(data), document_id)
    chunks = chunk_pages(
        pages,
        clean_name,
        chunk_size=cfg.chunk_size,
        chunk_overlap=cfg.chunk_overlap,
    )
    if not chunks:
        raise DocumentProcessingError(
            "No extractable text was found in this PDF. It may be scanned or "
            "image-only; OCR is not supported in this MVP, so the file was not "
            "indexed.",
            code="no_extractable_text",
        )

    meta = DocumentMeta(
        document_id=document_id,
        filename=clean_name,
        page_count=len(pages),
        content_hash=content_hash,
    )
    return meta, chunks


__all__ = ["assign_document_id", "content_sha256", "process_pdf"]
