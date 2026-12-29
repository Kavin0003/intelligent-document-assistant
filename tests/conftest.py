"""Pytest fixtures: paths, default settings, cached real embedder and corpus."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import Settings  # noqa: E402
from src.document_processing import process_pdf  # noqa: E402
from src.retrieval.embeddings import get_embedding_model  # noqa: E402
from src.retrieval.vector_store import DocumentRetriever  # noqa: E402

FIXTURES_DIR = ROOT / "samples" / "synthetic" / "fixtures"
CORPUS_DIR = ROOT / "samples" / "synthetic" / "corpus"


@pytest.fixture(scope="session")
def root() -> Path:
    return ROOT


@pytest.fixture(scope="session")
def fixtures_dir() -> Path:
    return FIXTURES_DIR


@pytest.fixture(scope="session")
def corpus_dir() -> Path:
    return CORPUS_DIR


@pytest.fixture(scope="session")
def default_settings() -> Settings:
    """Plan defaults with no environment influence."""
    return Settings()


@pytest.fixture(scope="session")
def embedder():
    """Real local SentenceTransformer model loaded once for the test session."""
    return get_embedding_model()


@pytest.fixture(scope="session")
def corpus_bundle(corpus_dir: Path) -> dict[str, Any]:
    metas = []
    chunks = []
    pages_by_chunk: dict[str, str] = {}
    for path in sorted(corpus_dir.glob("*.pdf")):
        meta, doc_chunks = process_pdf(path.read_bytes(), path.name)
        metas.append(meta)
        chunks.extend(doc_chunks)
    return {"metas": metas, "chunks": chunks}


@pytest.fixture(scope="session")
def corpus_retriever(embedder, corpus_bundle) -> DocumentRetriever:
    retriever = DocumentRetriever(embedder)
    retriever.build_index(corpus_bundle["chunks"])
    return retriever
