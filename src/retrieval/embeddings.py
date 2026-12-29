"""Local Sentence Transformers embeddings (normalized, CPU, globally cached read-only)."""

from __future__ import annotations

from functools import lru_cache
from typing import Sequence

import numpy as np

from src.config import EMBEDDING_DIMENSION, EMBEDDING_MODEL_NAME
from src.errors import EmbeddingError


class EmbeddingModel:
    """Thin wrapper around a local SentenceTransformer model.

    The wrapped model is read-only and safe to share across sessions; it never
    calls a remote API. Embeddings are L2-normalized float32 vectors so that
    FAISS inner product equals cosine similarity.
    """

    def __init__(self, model_name: str = EMBEDDING_MODEL_NAME) -> None:
        self.model_name = model_name
        try:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(model_name, device="cpu")
            get_dimension = getattr(
                self._model,
                "get_embedding_dimension",
                None,
            ) or getattr(self._model, "get_sentence_embedding_dimension")
            dimension = int(get_dimension())
        except Exception as exc:
            raise EmbeddingError(
                "The local embedding model could not be loaded. Check that "
                "sentence-transformers is installed and the model is available "
                "in the local cache (internet is needed for the first download).",
                code="embedding_model_unavailable",
            ) from exc
        if dimension != EMBEDDING_DIMENSION:
            raise EmbeddingError(
                f"Unexpected embedding dimension {dimension}; expected "
                f"{EMBEDDING_DIMENSION}.",
                code="embedding_dimension_mismatch",
            )
        self.dimension = dimension

    def encode(self, texts: Sequence[str], *, batch_size: int = 32) -> np.ndarray:
        """Return an ``(n, 384)`` float32 array of L2-normalized embeddings."""
        items = list(texts)
        if not items:
            return np.zeros((0, self.dimension), dtype=np.float32)
        try:
            raw = self._model.encode(
                items,
                batch_size=batch_size,
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
        except Exception as exc:
            raise EmbeddingError(
                "Embedding computation failed. Please retry.", code="embedding_error"
            ) from exc
        vectors = np.asarray(raw, dtype=np.float32)
        if vectors.ndim == 1:
            vectors = vectors.reshape(1, -1)
        if vectors.shape != (len(items), self.dimension):
            raise EmbeddingError(
                "Embedding computation returned an unexpected shape.",
                code="embedding_error",
            )
        # Defensive re-normalization guarantees unit L2 norm for IndexFlatIP.
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms[norms == 0.0] = 1.0
        normalized = (vectors / norms).astype(np.float32, copy=False)
        if not np.all(np.isfinite(normalized)):
            raise EmbeddingError(
                "Embedding computation produced invalid values.", code="embedding_error"
            )
        return normalized


@lru_cache(maxsize=4)
def get_embedding_model(model_name: str = EMBEDDING_MODEL_NAME) -> EmbeddingModel:
    """Load and cache the read-only embedding model once per process."""
    return EmbeddingModel(model_name)


def clear_embedding_cache() -> None:
    """Drop the cached model reference (used only by tests)."""
    get_embedding_model.cache_clear()


__all__ = ["EmbeddingModel", "clear_embedding_cache", "get_embedding_model"]
