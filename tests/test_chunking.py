"""Chunking invariants: page locality, exact offsets, size cap and overlap."""

from __future__ import annotations

from src.config import CHUNK_OVERLAP, CHUNK_SIZE
from src.document_processing.chunker import chunk_pages
from src.schemas import PageText


def _words(count: int) -> str:
    return " ".join(f"word{index}" for index in range(count))


def test_short_page_is_a_single_exact_chunk() -> None:
    page = PageText(document_id="doc_a", page_number=1, text="  short page text  ".strip())
    chunks = chunk_pages([page], "a.pdf")
    assert len(chunks) == 1
    chunk = chunks[0]
    assert chunk.chunk_id == "doc_a:p1:c0"
    assert chunk.text == page.text
    assert (chunk.start_offset, chunk.end_offset) == (0, len(page.text))
    assert chunk.filename == "a.pdf"


def test_long_page_chunk_invariants_with_plan_defaults() -> None:
    text = _words(400)  # 400 * ~7 chars > 800
    page = PageText(document_id="doc_long", page_number=3, text=text)
    chunks = chunk_pages([page], "long.pdf", chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
    assert len(chunks) >= 3
    assert chunks[0].start_offset == 0
    assert chunks[-1].end_offset == len(text)
    for index, chunk in enumerate(chunks):
        assert chunk.chunk_id == f"doc_long:p3:c{index}"
        assert chunk.page_number == 3
        assert chunk.document_id == "doc_long"
        assert chunk.text == text[chunk.start_offset : chunk.end_offset]
        assert len(chunk.text) <= CHUNK_SIZE
        assert chunk.text == chunk.text.strip()
        assert chunk.start_offset < chunk.end_offset
    # Contiguity: no gaps, and consecutive chunks overlap by at least the overlap.
    for previous, current in zip(chunks, chunks[1:]):
        assert current.start_offset <= previous.end_offset
        overlap = previous.end_offset - current.start_offset
        assert overlap >= CHUNK_OVERLAP
        assert text[previous.end_offset - overlap : previous.end_offset] == text[
            current.start_offset : current.start_offset + overlap
        ]


def test_overlap_is_snapped_to_word_boundaries() -> None:
    text = _words(120)
    chunks = chunk_pages(
        [PageText(document_id="d", page_number=1, text=text)],
        "w.pdf",
        chunk_size=100,
        chunk_overlap=20,
    )
    assert len(chunks) > 1
    word_chunks = [set(text.split())]
    for chunk in chunks:
        # Every chunk begins and ends on a whole word (never mid-token).
        assert chunk.text.split() and chunk.text[0] != " " and chunk.text[-1] != " "
        tokens = set(chunk.text.split())
        assert tokens <= word_chunks[0]
        for token in chunk.text.split():
            assert token.startswith("word")
    for previous, current in zip(chunks, chunks[1:]):
        assert previous.end_offset - current.start_offset >= 20
        # Overlap boundary is a whitespace boundary: no partial words.
        shared = text[current.start_offset : previous.end_offset]
        assert shared.startswith("word") and shared.endswith(tuple("0123456789"))


def test_pages_are_never_merged_and_blank_pages_are_skipped() -> None:
    pages = [
        PageText(document_id="doc_m", page_number=1, text=_words(200)),
        PageText(document_id="doc_m", page_number=2, text=""),
        PageText(document_id="doc_m", page_number=3, text="Page three text."),
    ]
    chunks = chunk_pages(pages, "m.pdf")
    assert {c.page_number for c in chunks} == {1, 3}
    page_one = [c for c in chunks if c.page_number == 1]
    page_three = [c for c in chunks if c.page_number == 3]
    assert len(page_one) > 1
    assert len(page_three) == 1
    assert page_three[0].chunk_id == "doc_m:p3:c0"
    assert all(c.text != "" for c in chunks)
    # Page-local numbering restarts on each page.
    assert [c.chunk_id for c in page_one] == [f"doc_m:p1:c{i}" for i in range(len(page_one))]


def test_whitespace_trimming_keeps_offsets_exact() -> None:
    text = "alpha " * 40 + "omega"
    chunks = chunk_pages(
        [PageText(document_id="doc_ws", page_number=1, text=text)],
        "ws.pdf",
        chunk_size=60,
        chunk_overlap=10,
    )
    for chunk in chunks:
        assert chunk.text == text[chunk.start_offset : chunk.end_offset]
        assert chunk.text.strip() == chunk.text
        assert len(chunk.text) <= 60


def test_no_chunk_when_all_pages_are_blank() -> None:
    pages = [PageText(document_id="d", page_number=1, text=""), PageText(document_id="d", page_number=2, text="   ")]
    # PageText.text is intentionally a free string; chunking trims blank text.
    assert chunk_pages(pages, "blank.pdf") == []


def test_long_unbroken_token_is_still_bounded() -> None:
    text = "x" * 150  # no whitespace at all
    chunks = chunk_pages(
        [PageText(document_id="doc_t", page_number=1, text=text)],
        "t.pdf",
        chunk_size=60,
        chunk_overlap=10,
    )
    assert len(chunks) >= 2
    assert all(len(c.text) <= 60 for c in chunks)
    assert chunks[0].start_offset == 0
    # Progress is guaranteed so the loop terminates with full coverage.
    assert chunks[-1].end_offset == len(text)
