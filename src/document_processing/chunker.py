"""Page-preserving chunking with exact cleaned-text offsets.

Chunks never span pages. Each chunk's ``text`` is exactly
``cleaned_page_text[start_offset:end_offset]`` for its page, and consecutive
chunks on a page overlap by at least ``chunk_overlap`` characters (snapped to
word boundaries where possible).
"""

from __future__ import annotations

from src.config import CHUNK_OVERLAP, CHUNK_SIZE
from src.schemas import Chunk, PageText


def _trim_span(text: str, start: int, end: int) -> tuple[int, int] | None:
    """Shrink ``[start, end)`` past leading/trailing whitespace; None if blank."""
    segment = text[start:end]
    stripped = segment.strip()
    if not stripped:
        return None
    leading = len(segment) - len(segment.lstrip())
    new_start = start + leading
    return new_start, new_start + len(stripped)


def _next_word_start(text: str, start: int, target: int) -> int | None:
    """Return the latest word start in ``(start, target]``, or ``None``.

    A word start is a non-whitespace character preceded by whitespace. Snapping
    the next chunk start to a word start at or before ``target`` guarantees the
    overlap never drops below the requested size.
    """
    index = min(target, len(text) - 1)
    while index > start:
        if not text[index].isspace() and text[index - 1].isspace():
            return index
        index -= 1
    return None


def _page_spans(text: str, chunk_size: int, chunk_overlap: int) -> list[tuple[int, int]]:
    """Compute non-empty (start, end) spans for one page of cleaned text."""
    n = len(text)
    if n == 0:
        return []
    if n <= chunk_size:
        span = _trim_span(text, 0, n)
        return [span] if span else []

    spans: list[tuple[int, int]] = []
    minimum_end = max(1, chunk_size // 2)
    cursor = 0
    while cursor < n:
        # Skip whitespace between chunks; spans never start or end on spaces.
        start = cursor
        while start < n and text[start].isspace():
            start += 1
        if start >= n:
            break

        end = min(start + chunk_size, n)
        if end < n:
            # Prefer ending on a whitespace boundary so words stay intact.
            boundary = end
            for index in range(end, start + minimum_end, -1):
                if text[index - 1].isspace():
                    boundary = index
                    break
            end = boundary

        span = _trim_span(text, start, end)
        if span is None:  # pragma: no cover - defensive; start is non-blank
            if end >= n:
                break
            cursor = end
            continue
        spans.append(span)
        trimmed_start, trimmed_end = span

        if end >= n:
            break
        # The overlap is measured from the *trimmed* end of the chunk actually
        # emitted, so trailing-whitespace trimming can never shorten it below
        # ``chunk_overlap``. Snapping to a word start only moves the next start
        # backwards, which increases the overlap.
        target = trimmed_end - chunk_overlap
        next_start = (
            _next_word_start(text, trimmed_start, target)
            if target > trimmed_start
            else None
        )
        if next_start is None:
            # No word boundary inside the overlap window (for example a single
            # very long unbroken token). Advance to the chunk end to guarantee
            # progress; keeping words whole takes priority over overlap here.
            next_start = end
        if next_start <= start:  # pragma: no cover - defensive progress guard
            next_start = end
        cursor = next_start
    return spans


def chunk_pages(
    pages: list[PageText],
    filename: str,
    *,
    chunk_size: int = CHUNK_SIZE,
    chunk_overlap: int = CHUNK_OVERLAP,
) -> list[Chunk]:
    """Chunk cleaned pages without ever crossing page boundaries."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and smaller than chunk_size")

    chunks: list[Chunk] = []
    for page in pages:
        if page.page_number < 1:
            raise ValueError("page_number must be one-based")
        spans = _page_spans(page.text, chunk_size, chunk_overlap)
        for local_index, (start, end) in enumerate(spans):
            chunks.append(
                Chunk(
                    chunk_id=f"{page.document_id}:p{page.page_number}:c{local_index}",
                    document_id=page.document_id,
                    filename=filename,
                    page_number=page.page_number,
                    text=page.text[start:end],
                    start_offset=start,
                    end_offset=end,
                )
            )
    return chunks


__all__ = ["chunk_pages"]
