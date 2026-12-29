"""Citation extraction, validation and metadata-only resolution."""

from __future__ import annotations

import pytest

from src.errors import CitationValidationError
from src.rag.citations import (
    build_excerpt,
    citation_matches_retrieved,
    extract_citation_markers,
    resolve_citations,
    validate_answer_citations,
)
from tests.helpers import make_retrieved


def test_extract_markers_unique_in_order_of_first_appearance() -> None:
    assert extract_citation_markers("A [S2]. B [S1]. C [S2] again.") == ["S2", "S1"]
    assert extract_citation_markers("no citations here") == []
    assert extract_citation_markers("") == []
    assert extract_citation_markers("zero padded [S01] and [S10]") == ["S1", "S10"]


def test_build_excerpt_is_bounded_and_whitespace_normalized() -> None:
    short = "  One   two\nthree  "
    assert build_excerpt(short) == "One two three"
    long_text = "word " * 200
    excerpt = build_excerpt(long_text)
    assert len(excerpt) <= 300
    assert excerpt.endswith("\u2026")
    assert not excerpt[:-1].endswith(" ")
    assert build_excerpt(long_text, 20).endswith("\u2026")
    assert len(build_excerpt(long_text, 20)) <= 20
    custom = build_excerpt("abcdefghij", 5)
    assert custom == "abcd\u2026"


def test_validate_answer_citations_accepts_consistent_sets() -> None:
    cited = validate_answer_citations(
        "Second fact [S2]. First fact [S1].", ["S1", "S2"], ["S1", "S2", "S3"]
    )
    assert cited == ["S2", "S1"]
    # A subset of sources may be cited as long as declarations match inline use.
    assert validate_answer_citations("Only one [S3].", ["S3"], ["S1", "S2", "S3"]) == ["S3"]
    # Duplicate declarations collapse.
    assert validate_answer_citations("Fact [S1].", ["S1", "S1"], ["S1"]) == ["S1"]


@pytest.mark.parametrize(
    ("answer", "evidence_ids", "expected_fragment"),
    [
        ("", ["S1"], "empty answer"),
        ("Answer without any citation.", ["S1"], "without any"),
        ("Fact [S9].", ["S9"], "not in the evidence"),
        ("Fact [S1].", [], "without declaring"),
        ("Fact [S1].", ["S9"], "not in the evidence"),
        ("Fact [S1].)", ["S1", "S2"], "does not cite every declared"),
        ("Fact [S1]. Other [S2].", ["S1"], "not declared"),
    ],
)
def test_validate_answer_citations_rejects_inconsistencies(
    answer: str, evidence_ids: list[str], expected_fragment: str
) -> None:
    with pytest.raises(CitationValidationError) as excinfo:
        validate_answer_citations(answer, evidence_ids, ["S1", "S2"])
    assert excinfo.value.code == "citation_validation_failed"
    assert expected_fragment in excinfo.value.message


def test_validate_answer_citations_rejects_malformed_evidence_ids() -> None:
    with pytest.raises(CitationValidationError):
        validate_answer_citations("Fact [S1].", "S1", ["S1"])  # type: ignore[arg-type]
    with pytest.raises(CitationValidationError):
        validate_answer_citations("Fact [S1].", [1], ["S1"])  # type: ignore[list-item]


def test_resolve_citations_uses_only_retrieved_chunk_metadata() -> None:
    chunk_one = make_retrieved(
        "doc_a:p1:c0",
        score=0.9,
        document_id="doc_a",
        filename="alpha.pdf",
        page_number=1,
        text="Alpha PDF page one text.",
    )
    chunk_two = make_retrieved(
        "doc_b:p4:c1",
        score=0.8,
        document_id="doc_b",
        filename="beta.pdf",
        page_number=4,
        text="Beta PDF page four text.",
    )
    sources = {"S1": chunk_one, "S2": chunk_two}
    citations = resolve_citations(["S2", "S1", "S2"], sources)
    assert [c.chunk_id for c in citations] == ["doc_b:p4:c1", "doc_a:p1:c0"]
    assert [c.filename for c in citations] == ["beta.pdf", "alpha.pdf"]
    assert [c.page_number for c in citations] == [4, 1]
    assert [c.document_id for c in citations] == ["doc_b", "doc_a"]
    assert citations[0].excerpt == "Beta PDF page four text."
    assert citations[1].excerpt == "Alpha PDF page one text."
    assert citation_matches_retrieved(citations[0], {r.chunk.chunk_id: r for r in (chunk_one, chunk_two)})


def test_resolve_citations_rejects_unknown_source_id() -> None:
    retrieved = make_retrieved("doc_a:p1:c0")
    with pytest.raises(CitationValidationError) as excinfo:
        resolve_citations(["S2"], {"S1": retrieved})
    assert excinfo.value.code == "citation_validation_failed"


def test_citation_matches_retrieved_detects_forged_or_wrong_metadata() -> None:
    retrieved = make_retrieved(
        "doc_a:p2:c0",
        document_id="doc_a",
        filename="alpha.pdf",
        page_number=2,
        text="The inspection found no defects. " * 20,
    )
    mapping = {"doc_a:p2:c0": retrieved}
    good = resolve_citations(["S1"], {"S1": retrieved})[0]
    assert citation_matches_retrieved(good, mapping)
    assert len(good.excerpt) == 300 and good.excerpt.endswith("\u2026")

    def mutate(**changes):
        return good.model_copy(update=changes)

    assert not citation_matches_retrieved(mutate(chunk_id="doc_fake:p1:c0"), mapping)
    assert not citation_matches_retrieved(mutate(filename="forged.pdf"), mapping)
    assert not citation_matches_retrieved(mutate(page_number=9), mapping)
    assert not citation_matches_retrieved(mutate(document_id="doc_other"), mapping)
    assert not citation_matches_retrieved(mutate(excerpt="Not the real chunk text."), mapping)
    assert not citation_matches_retrieved(mutate(excerpt=""), mapping)
    # An excerpt that is a valid prefix without the ellipsis also matches.
    without_ellipsis = good.excerpt.rstrip("\u2026")
    assert citation_matches_retrieved(mutate(excerpt=without_ellipsis), mapping)
