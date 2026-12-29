"""Session-specific FAISS vector index over normalized chunk embeddings."""

from __future__ import annotations

from typing import Iterable, Sequence

import faiss
import numpy as np

from src.config import EMBEDDING_DIMENSION, TOP_K
from src.errors import RetrievalError
from src.retrieval.embeddings import EmbeddingModel, get_embedding_model
from src.schemas import Chunk, RetrievedChunk


class DocumentRetriever:
    """In-memory, per-session FAISS ``IndexFlatIP`` retriever.

    Each instance owns its own index and chunk metadata; nothing is shared
    across sessions except the read-only embedding model. Inner product over
    L2-normalized vectors is cosine similarity.
    """

    def __init__(
        self,
        embedding_model: EmbeddingModel | None = None,
        *,
        default_top_k: int = TOP_K,
        embedding_dimension: int = EMBEDDING_DIMENSION,
    ) -> None:
        self._embedding_model = embedding_model
        self._default_top_k = default_top_k
        self._dimension = embedding_dimension
        self._index: faiss.IndexFlatIP | None = None
        self._chunks: list[Chunk] = []
        self._chunk_ids: list[str] = []

    # --- Introspection -------------------------------------------------------
    @property
    def is_empty(self) -> bool:
        return self._index is None or self._index.ntotal == 0

    @property
    def chunk_count(self) -> int:
        return 0 if self._index is None else int(self._index.ntotal)

    @property
    def document_ids(self) -> set[str]:
        return {chunk.document_id for chunk in self._chunks}

    @property
    def index_type(self) -> str:
        return "none" if self._index is None else type(self._index).__name__

    @property
    def dimension(self) -> int:
        return self._dimension

    # --- Internal helpers ----------------------------------------------------
    def _embedder(self) -> EmbeddingModel:
        if self._embedding_model is None:
            self._embedding_model = get_embedding_model()
        return self._embedding_model

    # --- Public API ----------------------------------------------------------
    def build_index(self, chunks: Iterable[Chunk]) -> None:
        """Embed ``chunks`` and atomically replace this session's index.

        The new index is fully built before being swapped in, so a failure
        (e.g. embedding error) leaves any previously indexed documents intact.
        """
        chunk_list = list(chunks)
        ids = [chunk.chunk_id for chunk in chunk_list]
        if len(set(ids)) != len(ids):
            raise RetrievalError(
                "Duplicate chunk identifiers were provided to the index.",
                code="duplicate_chunk_id",
            )

        if not chunk_list:
            # Empty index: valid state (e.g. after clear), no embedder needed.
            empty = faiss.IndexFlatIP(self._dimension)
            self._index = empty
            self._chunks = []
            self._chunk_ids = []
            return

        embedder = self._embedder()
        if embedder.dimension != self._dimension:
            raise RetrievalError(
                "Embedding model dimension does not match the index dimension.",
                code="index_dimension_mismatch",
            )
        vectors = embedder.encode([chunk.text for chunk in chunk_list])
        vectors = np.ascontiguousarray(vectors, dtype=np.float32)
        if vectors.shape != (len(chunk_list), self._dimension):
            raise RetrievalError(
                "Embedding matrix shape does not match the chunk count.",
                code="index_build_failed",
            )
        index = faiss.IndexFlatIP(self._dimension)
        index.add(vectors)
        # Atomic swap only after everything succeeded.
        self._index = index
        self._chunks = chunk_list
        self._chunk_ids = ids

    def search(self, question: str, top_k: int = TOP_K) -> list[RetrievedChunk]:
        """Return up to ``top_k`` most similar chunks, highest cosine first."""
        query = (question or "").strip()
        if not query:
            raise RetrievalError("Question must not be empty.", code="empty_question")
        if self._index is None or self._index.ntotal == 0:
            return []
        if top_k < 1:
            raise RetrievalError(
                "top_k must be a positive integer.", code="invalid_top_k"
            )
        k = min(int(top_k), int(self._index.ntotal))
        query_vector = np.ascontiguousarray(
            self._embedder().encode([query]), dtype=np.float32
        )
        scores, indices = self._index.search(query_vector, k)
        results: list[RetrievedChunk] = []
        for score, index in zip(scores[0], indices[0]):
            idx = int(index)
            if idx < 0 or idx >= len(self._chunks):
                continue
            if not np.isfinite(score):
                continue
            results.append(
                RetrievedChunk(chunk=self._chunks[idx], score=float(score))
            )
        results.sort(key=lambda item: item.score, reverse=True)
        return results

    def clear(self) -> None:
        """Drop the index and all chunk references held by this session."""
        self._index = None
        self._chunks = []
        self._chunk_ids = []


__all__ = ["DocumentRetriever"]
