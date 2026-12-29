"""Local embeddings and session-specific FAISS retrieval."""

from src.retrieval.embeddings import (
    EmbeddingModel,
    clear_embedding_cache,
    get_embedding_model,
)
from src.retrieval.vector_store import DocumentRetriever

__all__ = [
    "DocumentRetriever",
    "EmbeddingModel",
    "clear_embedding_cache",
    "get_embedding_model",
]
