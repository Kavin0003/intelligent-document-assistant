"""Citation extraction, validation and metadata-only resolution.

Citations are built exclusively from the retrieved ``Chunk`` objects that were
placed in the prompt context. The language model only supplies ``[S#]`` source
IDs; any filename, page, chunk ID or excerpt it might invent is never trusted.
"""

from __future__ import annotations

import re
from typing import Iterable, Mapping, Sequence

from src.errors import CitationValidationError
from src.schemas import Citation, RetrievedChunk

CITATION_PATTERN = re.compile(r"\[S(\d+)\]")
DEFAULT_EXCERPT_CHARS = 300


def extract_citation_markers(answer: str) -> list[str]:
    """Return unique ``S#`` source IDs in order of first appearance."""
    seen: set[str] = set()
    ordered: list[str] = []
    for match in CITATION_PATTERN.finditer(answer or ""):
        source_id = f"S{int(match.group(1))}"
        if source_id not in seen:
            seen.add(source_id)
            ordered.append(source_id)
    return ordered


def build_excerpt(text: str, max_chars: int = DEFAULT_EXCERPT_CHARS) -> str:
    """Create a bounded, whitespace-normalized excerpt from chunk metadata."""
    compact = " ".join((text or "").split())
    if len(compact) <= max_chars:
        return compact
    return compact[: max(0, max_chars - 1)].rstrip() + "\u2026"


def validate_answer_citations(
    answer: str,
    evidence_ids: Sequence[str],
    valid_source_ids: Iterable[str],
) -> list[str]:
    """Validate citation consistency for an ``answered`` response.

    Rules enforced (raises ``CitationValidationError`` on violation):
      * the answer contains at least one ``[S#]`` citation;
      * every inline citation refers to a source ID present in the prompt;
      * every declared evidence ID refers to a source ID present in the prompt;
      * declared evidence IDs and inline citations are the same set.

    Returns the cited source IDs in order of first appearance.
    """
    valid = set(valid_source_ids)

    if not isinstance(answer, str) or not answer.strip():
        raise CitationValidationError(
            "The provider returned an empty answer with status 'answered'.",
            code="citation_validation_failed",
        )
    markers = extract_citation_markers(answer)
    if not markers:
        raise CitationValidationError(
            "The provider answered without any [S#] citations, so the answer "
            "was rejected.",
            code="citation_validation_failed",
        )
    unknown_markers = [marker for marker in markers if marker not in valid]
    if unknown_markers:
        raise CitationValidationError(
            "The provider cited source IDs that were not in the evidence: "
            f"{', '.join(unknown_markers)}. The answer was rejected.",
            code="citation_validation_failed",
        )

    if not isinstance(evidence_ids, (list, tuple)) or any(
        not isinstance(item, str) for item in evidence_ids
    ):
        raise CitationValidationError(
            "The provider returned malformed evidence IDs.", code="citation_validation_failed"
        )
    declared: list[str] = []
    for item in evidence_ids:
        if item not in declared:
            declared.append(item)
    if not declared:
        raise CitationValidationError(
            "The provider answered without declaring any evidence IDs.",
            code="citation_validation_failed",
        )
    unknown_declared = [item for item in declared if item not in valid]
    if unknown_declared:
        raise CitationValidationError(
            "The provider declared evidence IDs that were not in the evidence: "
            f"{', '.join(unknown_declared)}. The answer was rejected.",
            code="citation_validation_failed",
        )
    declared_not_cited = [item for item in declared if item not in markers]
    if declared_not_cited:
        raise CitationValidationError(
            "The answer text does not cite every declared evidence ID: "
            f"{', '.join(declared_not_cited)}. The answer was rejected.",
            code="citation_validation_failed",
        )
    cited_not_declared = [marker for marker in markers if marker not in declared]
    if cited_not_declared:
        raise CitationValidationError(
            "The answer cites evidence IDs that were not declared: "
            f"{', '.join(cited_not_declared)}. The answer was rejected.",
            code="citation_validation_failed",
        )
    return markers


def resolve_citations(
    source_ids: Sequence[str],
    sources: Mapping[str, RetrievedChunk],
    *,
    excerpt_chars: int = DEFAULT_EXCERPT_CHARS,
) -> list[Citation]:
    """Map validated source IDs to ``Citation`` objects from retrieved metadata.

    Only the trusted ``sources`` mapping (built by the context builder from
    retrieved chunks) is consulted. No provider-supplied metadata is used.
    """
    resolved: list[Citation] = []
    seen: set[str] = set()
    for source_id in source_ids:
        if source_id in seen:
            continue
        retrieved = sources.get(source_id)
        if retrieved is None:
            raise CitationValidationError(
                "A citation could not be matched to retrieved evidence.",
                code="citation_validation_failed",
            )
        chunk = retrieved.chunk
        resolved.append(
            Citation(
                chunk_id=chunk.chunk_id,
                document_id=chunk.document_id,
                filename=chunk.filename,
                page_number=chunk.page_number,
                excerpt=build_excerpt(chunk.text, excerpt_chars),
            )
        )
        seen.add(source_id)
    return resolved


def citation_matches_retrieved(
    citation: Citation, retrieved_by_chunk_id: Mapping[str, RetrievedChunk]
) -> bool:
    """Independently check that a citation matches real retrieved chunk metadata."""
    retrieved = retrieved_by_chunk_id.get(citation.chunk_id)
    if retrieved is None:
        return False
    chunk = retrieved.chunk
    if (
        citation.document_id != chunk.document_id
        or citation.filename != chunk.filename
        or citation.page_number != chunk.page_number
    ):
        return False
    normalized_chunk = " ".join(chunk.text.split())
    normalized_excerpt = citation.excerpt.rstrip("\u2026")
    return bool(normalized_excerpt) and normalized_chunk.startswith(normalized_excerpt)


__all__ = [
    "CITATION_PATTERN",
    "DEFAULT_EXCERPT_CHARS",
    "build_excerpt",
    "citation_matches_retrieved",
    "extract_citation_markers",
    "resolve_citations",
    "validate_answer_citations",
]
