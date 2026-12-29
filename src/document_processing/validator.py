"""PDF validation: reject wrong types, empty, oversized, corrupt and encrypted files."""

from __future__ import annotations

import io
import os

from pypdf import PdfReader

from src.config import MAX_PDF_BYTES, MAX_PDF_PAGES
from src.errors import DocumentValidationError

_PDF_MAGIC = b"%PDF-"


def sanitize_filename(filename: str) -> str:
    """Return a display-only basename for an uploaded filename.

    Uploaded bytes are never written to disk, so this is purely defensive
    hygiene for UI labels, citations and logs (no path traversal characters).
    """
    if not isinstance(filename, str):
        return ""
    name = filename.replace("\\", "/").split("/")[-1]
    name = "".join(ch for ch in name if ch.isprintable()).strip()
    return os.path.basename(name)


def validate_pdf(
    data: bytes,
    filename: str,
    *,
    max_bytes: int = MAX_PDF_BYTES,
    max_pages: int = MAX_PDF_PAGES,
) -> None:
    """Validate uploaded PDF bytes or raise ``DocumentValidationError``.

    Validation is performed in memory. No temporary files are created.
    """
    clean_name = sanitize_filename(filename)
    if not clean_name:
        raise DocumentValidationError(
            "Please choose a PDF file to upload.", code="invalid_file_type"
        )
    if not clean_name.lower().endswith(".pdf"):
        raise DocumentValidationError(
            "Unsupported file type. Only .pdf files are accepted; other formats "
            "are out of scope for this MVP.",
            code="invalid_file_type",
        )
    if not isinstance(data, (bytes, bytearray)):
        raise DocumentValidationError(
            "The uploaded file could not be read as bytes.", code="empty_file"
        )
    if len(data) == 0:
        raise DocumentValidationError(
            "The uploaded file is empty (0 bytes).", code="empty_file"
        )
    if len(data) > max_bytes:
        limit_mb = max_bytes / (1024 * 1024)
        raise DocumentValidationError(
            f"The PDF is too large ({len(data) / (1024 * 1024):.1f} MB). "
            f"The per-file limit is {limit_mb:.0f} MB.",
            code="file_too_large",
        )
    # PDF readers tolerate leading junk before the header; check the first KiB.
    if _PDF_MAGIC not in data[:1024]:
        raise DocumentValidationError(
            "The file is not a valid PDF (missing %PDF header). It may be corrupt "
            "or renamed from another format.",
            code="corrupt_pdf",
        )

    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
    except Exception as exc:  # pypdf raises several exception types
        raise DocumentValidationError(
            "The PDF could not be parsed. The file appears to be corrupt or "
            "incomplete.",
            code="corrupt_pdf",
        ) from exc

    try:
        encrypted = bool(reader.is_encrypted)
    except Exception as exc:
        raise DocumentValidationError(
            "The PDF structure could not be read. The file appears to be corrupt.",
            code="corrupt_pdf",
        ) from exc
    if encrypted:
        raise DocumentValidationError(
            "This PDF is encrypted or password-protected. Encrypted files are not "
            "supported; please upload an unencrypted PDF.",
            code="encrypted_pdf",
        )

    try:
        page_count = len(reader.pages)
    except Exception as exc:
        raise DocumentValidationError(
            "The PDF page tree could not be read. The file appears to be corrupt.",
            code="corrupt_pdf",
        ) from exc
    if page_count == 0:
        raise DocumentValidationError(
            "The PDF contains no pages.", code="corrupt_pdf"
        )
    if page_count > max_pages:
        raise DocumentValidationError(
            f"The PDF has {page_count} pages, exceeding the per-file limit of "
            f"{max_pages} pages.",
            code="too_many_pages",
        )


__all__ = ["sanitize_filename", "validate_pdf"]
