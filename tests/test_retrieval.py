"""Real embedding + FAISS retrieval tests (cached local model, no network)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from src.errors import EmbeddingError, RetrievalError
from src.retrieval.vector_store import DocumentRetriever
from tests.helpers import FakeEmbedder, make_chunk


def test_real_embedding_model_dimension_and_normalization(embedder) -> None:
    vectors = embedder.encode(["hello world", "pdf question answering", ""])
    assert vectors.shape == (3, 384)
    assert vectors.dtype == np.float32
    assert np.all(np.isfinite(vectors))
    norms = np.linalg.norm(vectors, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-5)
    empty = embedder.encode([])
    assert empty.shape == (0, 384)
    assert embedder.dimension == 384
    # Deterministic: encoding the same text twice gives identical vectors.
    again = embedder.encode(["hello world"])
    assert np.array_equal(again[0], vectors[0])


def test_corpus_retriever_builds_normalized_faiss_index(corpus_bundle, corpus_retriever) -> None:
    assert corpus_retriever.index_type == "IndexFlatIP"
    assert corpus_retriever.dimension == 384
    assert corpus_retriever.chunk_count == len(corpus_bundle["chunks"]) == 19
    assert not corpus_retriever.is_empty
    assert len(corpus_retriever.document_ids) == 5


def test_retrieval_returns_top_k_sorted_cosine_scores(corpus_retriever) -> None:
    results = corpus_retriever.search(
        "What is the peak power output of the Aurora Home Battery?", top_k=5
    )
    assert len(results) == 5
    scores = [r.score for r in results]
    assert scores == sorted(scores, reverse=True)
    assert all(math.isfinite(s) for s in scores)
    assert all(-1.0001 <= s <= 1.0001 for s in scores)
    assert len({r.chunk.chunk_id for r in results}) == 5
    top = results[0]
    assert top.chunk.filename == "aurora_battery_handbook.pdf"
    assert top.chunk.page_number == 1
    assert top.score >= 0.6


def test_retrieval_semantic_matches_known_gold_pages(corpus_retriever) -> None:
    checks = [
        ("Where must the Aurora Home Battery H1 be mounted?", "aurora_battery_handbook.pdf", 2),
        ("What is the one-way fixed route fare on Helios Regional Transit?", "helios_transit_guide.pdf", 1),
        ("How often are backups taken for the Veridian Climate Data Platform?", "veridian_cloud_energy_sla.pdf", 5),
    ]
    for question, filename, page in checks:
        results = corpus_retriever.search(question, top_k=5)
        assert results, question
        assert (results[0].chunk.filename, results[0].chunk.page_number) == (filename, page), question


def test_top_k_larger_than_index_returns_all_chunks(corpus_retriever) -> None:
    results = corpus_retriever.search("battery warranty", top_k=50)
    assert len(results) == 19
    assert len({r.chunk.chunk_id for r in results}) == 19


def test_empty_index_search_returns_empty_list() -> None:
    retriever = DocumentRetriever(FakeEmbedder())
    assert retriever.is_empty
    assert retriever.chunk_count == 0
    assert retriever.index_type == "none"
    assert retriever.search("anything") == []
    retriever.clear()
    assert retriever.is_empty


def test_search_validates_query_and_top_k() -> None:
    retriever = DocumentRetriever(FakeEmbedder())
    retriever.build_index([make_chunk()])
    with pytest.raises(RetrievalError) as excinfo:
        retriever.search("   ")
    assert excinfo.value.code == "empty_question"
    with pytest.raises(RetrievalError) as excinfo:
        retriever.search("valid", top_k=0)
    assert excinfo.value.code == "invalid_top_k"


def test_build_index_rejects_duplicate_chunk_ids_and_keeps_old_index() -> None:
    retriever = DocumentRetriever(FakeEmbedder())
    original = make_chunk("doc_a:p1:c0", text="original chunk")
    retriever.build_index([original])
    duplicate_a = make_chunk("doc_dup:p1:c0", text="one")
    duplicate_b = make_chunk("doc_dup:p1:c0", text="two")
    with pytest.raises(RetrievalError) as excinfo:
        retriever.build_index([duplicate_a, duplicate_b])
    assert excinfo.value.code == "duplicate_chunk_id"
    # Atomic failure: the old index is still active.
    assert retriever.chunk_count == 1
    hits = retriever.search("original")
    assert hits and hits[0].chunk.chunk_id == "doc_a:p1:c0"


def test_embedding_failure_during_rebuild_preserves_previous_index() -> None:
    embedder = FakeEmbedder()
    retriever = DocumentRetriever(embedder)
    first = make_chunk("doc_a:p1:c0", document_id="doc_a", text="first document chunk")
    retriever.build_index([first])
    assert retriever.chunk_count == 1

    embedder.fail = True
    replacement = make_chunk("doc_b:p1:c0", document_id="doc_b", text="replacement chunk")
    with pytest.raises(EmbeddingError) as excinfo:
        retriever.build_index([first, replacement])
    assert excinfo.value.code == "embedding_error"
    # The previous index and chunk metadata survive untouched.
    assert retriever.chunk_count == 1
    assert retriever.document_ids == {"doc_a"}
    # Once the embedder recovers, the original index is still the one searched.
    embedder.fail = False
    hits = retriever.search("anything")
    assert hits and hits[0].chunk.chunk_id == "doc_a:p1:c0"


def test_dimension_mismatch_is_reported() -> None:
    retriever = DocumentRetriever(FakeEmbedder(dimension=8))
    with pytest.raises(RetrievalError) as excinfo:
        retriever.build_index([make_chunk()])
    assert excinfo.value.code == "index_dimension_mismatch"


def test_clear_drops_index_and_chunks() -> None:
    retriever = DocumentRetriever(FakeEmbedder())
    retriever.build_index([make_chunk()])
    assert retriever.chunk_count == 1
    retriever.clear()
    assert retriever.is_empty
    assert retriever.chunk_count == 0
    assert retriever.search("anything") == []


def test_retrievers_do_not_share_index_state(corpus_bundle, embedder) -> None:
    chunks = corpus_bundle["chunks"]
    one = DocumentRetriever(embedder)
    two = DocumentRetriever(embedder)
    one.build_index(chunks[:3])
    two.build_index(chunks[3:6])
    assert one.chunk_count == 3 and two.chunk_count == 3
    one_ids = {hit.chunk.chunk_id for hit in one.search("question", top_k=10)}
    two_ids = {hit.chunk.chunk_id for hit in two.search("question", top_k=10)}
    assert one_ids.isdisjoint(two_ids)
    one.clear()
    assert one.is_empty and two.chunk_count == 3
