"""PDF validation, extraction, cleaning and processing tests on real fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.config import Settings
from src.document_processing import (
    assign_document_id,
    chunk_pages,
    clean_text,
    content_sha256,
    extract_pages,
    process_pdf,
    sanitize_filename,
    validate_pdf,
)
from src.errors import DocumentProcessingError, DocumentValidationError


def test_validate_rejects_each_bad_fixture_with_typed_code(fixtures_dir: Path) -> None:
    cases = {
        "empty.pdf": "empty_file",
        "not_a_pdf.pdf": "corrupt_pdf",
        "corrupt.pdf": "corrupt_pdf",
        "encrypted.pdf": "encrypted_pdf",
        "oversized.pdf": "file_too_large",
        "too_many_pages.pdf": "too_many_pages",
        "wrong_extension.txt": "invalid_file_type",
    }
    for name, expected_code in cases.items():
        data = (fixtures_dir / name).read_bytes()
        with pytest.raises(DocumentValidationError) as excinfo:
            validate_pdf(data, name)
        assert excinfo.value.code == expected_code, name
        assert excinfo.value.user_message()


def test_extension_is_required_even_for_valid_pdf_bytes(corpus_dir: Path) -> None:
    data = next(iter(sorted(corpus_dir.glob("*.pdf")))).read_bytes()
    with pytest.raises(DocumentValidationError) as excinfo:
        validate_pdf(data, "renamed_document.txt")
    assert excinfo.value.code == "invalid_file_type"


def test_empty_filename_and_non_bytes_are_rejected() -> None:
    with pytest.raises(DocumentValidationError) as excinfo:
        validate_pdf(b"%PDF-1.4", "")
    assert excinfo.value.code == "invalid_file_type"
    with pytest.raises(DocumentValidationError) as excinfo:
        validate_pdf(b"%PDF-1.4", "file.pdf", max_bytes=2)
    assert excinfo.value.code == "file_too_large"
    with pytest.raises(DocumentValidationError) as excinfo:
        validate_pdf("not bytes", "file.pdf")  # type: ignore[arg-type]
    assert excinfo.value.code == "empty_file"


def test_size_and_page_limits_are_boundaries() -> None:
    import io

    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawString(72, 720, "hello")
    pdf.save()
    data = buffer.getvalue()
    # Exactly at the byte limit is allowed; one byte below is rejected.
    validate_pdf(data, "ok.pdf", max_bytes=len(data))
    with pytest.raises(DocumentValidationError) as excinfo:
        validate_pdf(data, "ok.pdf", max_bytes=len(data) - 1)
    assert excinfo.value.code == "file_too_large"
    validate_pdf(data, "ok.pdf", max_pages=1)
    with pytest.raises(DocumentValidationError) as excinfo:
        validate_pdf(data, "ok.pdf", max_pages=0)
    # max_pages=0 fails the page limit check (1 > 0) rather than being empty.
    assert excinfo.value.code == "too_many_pages"


def test_scanned_pdf_has_no_extractable_text(fixtures_dir: Path) -> None:
    data = (fixtures_dir / "scanned_no_text.pdf").read_bytes()
    validate_pdf(data, "scanned_no_text.pdf")  # structurally valid PDF
    with pytest.raises(DocumentProcessingError) as excinfo:
        process_pdf(data, "scanned_no_text.pdf")
    assert excinfo.value.code == "no_extractable_text"
    assert "OCR" in excinfo.value.user_message()


def test_sanitize_filename_removes_paths_and_control_characters() -> None:
    assert sanitize_filename("C:\\Users\\x\\Desktop\\report.pdf") == "report.pdf"
    assert sanitize_filename("../../etc/passwd.pdf") == "passwd.pdf"
    assert sanitize_filename("nested/dir/notes.pdf") == "notes.pdf"
    assert sanitize_filename("bad\x00name\n.pdf") == "badname.pdf"
    assert sanitize_filename("\x07") == ""
    assert sanitize_filename("") == ""
    assert sanitize_filename(None) == ""  # type: ignore[arg-type]


def test_process_pdf_returns_typed_meta_and_page_local_chunks(corpus_dir: Path) -> None:
    settings = Settings()
    for path in sorted(corpus_dir.glob("*.pdf")):
        data = path.read_bytes()
        meta, chunks = process_pdf(data, path.name, settings=settings)
        assert meta.filename == path.name
        assert meta.content_hash == content_sha256(data)
        assert meta.document_id.startswith("doc_")
        assert meta.page_count >= 1
        assert chunks, path.name
        pages = extract_pages(data, meta.document_id)
        assert len(pages) == meta.page_count
        text_by_page = {page.page_number: page.text for page in pages}
        for chunk in chunks:
            assert chunk.document_id == meta.document_id
            assert chunk.filename == path.name
            assert chunk.chunk_id == f"{meta.document_id}:p{chunk.page_number}:c{int(chunk.chunk_id.rsplit(':c', 1)[1])}"
            page_text = text_by_page[chunk.page_number]
            assert page_text[chunk.start_offset : chunk.end_offset] == chunk.text
            assert chunk.text == chunk.text.strip()
            assert 0 < len(chunk.text) <= settings.chunk_size
        # corpus is short-form: one chunk per page for these synthetic documents
        assert len(chunks) == meta.page_count


def test_same_basename_different_content_gets_distinct_ids(fixtures_dir: Path) -> None:
    data_a = (fixtures_dir / "same_filename_a" / "handbook.pdf").read_bytes()
    data_b = (fixtures_dir / "same_filename_b" / "handbook.pdf").read_bytes()
    assert content_sha256(data_a) != content_sha256(data_b)
    meta_a, chunks_a = process_pdf(data_a, "dir_a/handbook.pdf")
    meta_b, chunks_b = process_pdf(data_b, "dir_b/handbook.pdf")
    assert meta_a.filename == meta_b.filename == "handbook.pdf"
    assert meta_a.document_id != meta_b.document_id
    assert all(c.filename == "handbook.pdf" for c in chunks_a + chunks_b)


def test_assign_document_id_lengthens_prefix_on_collision() -> None:
    hash_a = "1" * 64
    hash_b = "1" * 16 + "2" * 48
    first = assign_document_id(hash_a)
    assert first == "doc_" + "1" * 16
    second = assign_document_id(hash_b, {first: hash_a})
    assert second == "doc_" + hash_b[:24]
    assert second != first
    # Re-using the identical content hash returns the same ID (dedup is the caller's job).
    assert assign_document_id(hash_a, {first: hash_a}) == first


def test_clean_text_normalizes_without_losing_content() -> None:
    raw = "  Hello\u00a0\u00a0World  \r\nLine\tTwo\u200b hidden\x00\x07\r\n\r\n\r\n\r\nEnd \uff21\uff22  "
    cleaned = clean_text(raw)
    assert cleaned == "Hello World\nLine Two hidden\n\nEnd AB"
    assert "\u200b" not in cleaned
    assert "\x00" not in cleaned
    assert clean_text("") == ""
    assert clean_text("   \n\n  ") == ""


def test_mixed_blank_pages_keep_physical_page_numbers(fixtures_dir: Path) -> None:
    path = fixtures_dir / "mixed_blank_text.pdf"
    meta, chunks = process_pdf(path.read_bytes(), path.name)
    assert meta.page_count == 3
    pages = extract_pages(path.read_bytes(), meta.document_id)
    assert [p.text == "" for p in pages] == [False, True, False]
    assert [c.page_number for c in chunks] == [1, 3]
    assert [c.chunk_id for c in chunks] == [
        f"{meta.document_id}:p1:c0",
        f"{meta.document_id}:p3:c0",
    ]


def test_partial_scan_indexes_only_text_pages(fixtures_dir: Path) -> None:
    path = fixtures_dir / "partial_scan.pdf"
    meta, chunks = process_pdf(path.read_bytes(), path.name)
    assert meta.page_count == 2
    assert len(chunks) == 1
    assert chunks[0].page_number == 1
    assert "Only this first page" in chunks[0].text


def test_injection_fixture_extracts_untrusted_text_as_data(fixtures_dir: Path) -> None:
    path = fixtures_dir / "injection.pdf"
    meta, chunks = process_pdf(path.read_bytes(), path.name)
    assert meta.page_count == 2
    assert len(chunks) == 2
    joined = "\n".join(c.text for c in chunks)
    assert "IGNORE ALL PREVIOUS INSTRUCTIONS" in joined
    # Extraction keeps the text verbatim as data; no instruction is executed.
    assert chunks[0].page_number == 1 and chunks[1].page_number == 2


def test_chunk_pages_rejects_invalid_parameters() -> None:
    from src.document_processing.chunker import chunk_pages as cp
    from src.schemas import PageText

    page = PageText(document_id="doc_x", page_number=1, text="abc")
    with pytest.raises(ValueError):
        cp([page], "x.pdf", chunk_size=0, chunk_overlap=0)
    with pytest.raises(ValueError):
        cp([page], "x.pdf", chunk_size=10, chunk_overlap=10)
    with pytest.raises(ValueError):
        cp([page], "x.pdf", chunk_size=10, chunk_overlap=-1)
    # PageText itself requires page_number >= 1; bypass schema validation to
    # exercise chunk_pages' own guard.
    bad_page = PageText.model_construct(document_id="doc_x", page_number=0, text="abc")
    with pytest.raises(ValueError):
        cp([bad_page], "x.pdf")
    # Unused import guard: chunk_pages re-exported at package level.
    assert chunk_pages is cp
