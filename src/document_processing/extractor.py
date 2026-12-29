"""Per-page text extraction and cleaning with physical one-based page numbers."""

from __future__ import annotations

import io
import re
import unicodedata

from pypdf import PdfReader

from src.errors import DocumentProcessingError
from src.schemas import PageText

_ZERO_WIDTH = dict.fromkeys(map(ord, "\u00ad\u200b\u200c\u200d\ufeff"), None)
_CONTROL_EXCEPT_NEWLINE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(text: str) -> str:
    """Deterministically clean extracted page text.

    Steps: Unicode NFKC normalization, newline normalization, removal of
    zero-width/soft-hyphen characters, control-character removal, per-line
    whitespace collapsing and trimming, and collapsing of 3+ newlines to a
    blank line. The result is the text used for chunking and offset math.
    """
    if not text:
        return ""
    normalized = unicodedata.normalize("NFKC", text)
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
    normalized = normalized.replace("\u00a0", " ").replace("\t", " ")
    normalized = normalized.translate(_ZERO_WIDTH)
    normalized = _CONTROL_EXCEPT_NEWLINE.sub("", normalized)
    lines = [re.sub(r" {2,}", " ", line).strip() for line in normalized.split("\n")]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def extract_pages(data: bytes, document_id: str) -> list[PageText]:
    """Extract cleaned text for every physical page (1-based, blanks retained)."""
    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        raw_pages = list(reader.pages)
    except Exception as exc:
        raise DocumentProcessingError(
            "The PDF could not be read for text extraction. The file may be "
            "corrupt.",
            code="corrupt_pdf",
        ) from exc

    pages: list[PageText] = []
    for page_number, page in enumerate(raw_pages, start=1):
        try:
            raw = page.extract_text() or ""
        except Exception:
            # A single unreadable page is treated as empty; if every page is
            # unreadable/empty the caller rejects the document as no-text.
            raw = ""
        pages.append(
            PageText(
                document_id=document_id,
                page_number=page_number,
                text=clean_text(raw),
            )
        )
    return pages


__all__ = ["clean_text", "extract_pages"]
