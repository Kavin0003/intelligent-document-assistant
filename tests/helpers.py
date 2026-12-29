"""Shared test doubles and builders (no network, no real credentials)."""

from __future__ import annotations

from typing import Any, Callable, Sequence

from src.rag.providers import LLMProvider
from src.schemas import Chunk, RetrievedChunk


class RecordingProvider(LLMProvider):
    """Scripted provider double that records prompts and returns queued output."""

    def __init__(
        self,
        responses: Sequence[str] | str | None = None,
        *,
        error: BaseException | None = None,
        name: str = "scripted",
        requires_cloud_context: bool = False,
        is_mock: bool = False,
    ) -> None:
        if isinstance(responses, str):
            responses = [responses]
        self.responses: list[str] = list(responses or [])
        self.error = error
        self.calls: list[tuple[str, str]] = []
        self.name = name
        self.requires_cloud_context = requires_cloud_context
        self.is_mock = is_mock

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        self.calls.append((system_prompt, user_prompt))
        if self.error is not None:
            raise self.error
        if not self.responses:
            raise AssertionError("RecordingProvider has no scripted response left")
        if len(self.responses) == 1:
            return self.responses[0]
        return self.responses.pop(0)


def make_chunk(
    chunk_id: str = "doc_test:p1:c0",
    *,
    document_id: str = "doc_test",
    filename: str = "test.pdf",
    page_number: int = 1,
    text: str = "The Orchard Lane bridge was inspected on 14 May.",
    start_offset: int = 0,
    end_offset: int | None = None,
) -> Chunk:
    return Chunk(
        chunk_id=chunk_id,
        document_id=document_id,
        filename=filename,
        page_number=page_number,
        text=text,
        start_offset=start_offset,
        end_offset=end_offset if end_offset is not None else start_offset + len(text),
    )


def make_retrieved(
    chunk_id: str = "doc_test:p1:c0",
    score: float = 0.8,
    *,
    document_id: str = "doc_test",
    filename: str = "test.pdf",
    page_number: int = 1,
    text: str = "The Orchard Lane bridge was inspected on 14 May. The warranty period is 5 years.",
) -> RetrievedChunk:
    return RetrievedChunk(
        chunk=make_chunk(
            chunk_id,
            document_id=document_id,
            filename=filename,
            page_number=page_number,
            text=text,
        ),
        score=score,
    )


class FakeChatModel:
    """Fake LangChain-style chat model for GeminiProvider adapter tests."""

    def __init__(self, outcomes: Sequence[Any]) -> None:
        self.outcomes = list(outcomes)
        self.calls: list[Any] = []

    def invoke(self, messages: Any) -> Any:
        self.calls.append(messages)
        if not self.outcomes:
            raise AssertionError("FakeChatModel has no scripted outcomes left")
        outcome = self.outcomes.pop(0) if len(self.outcomes) > 1 else self.outcomes[0]
        if isinstance(outcome, BaseException):
            raise outcome
        if isinstance(outcome, Callable):
            return outcome(messages)
        return outcome


class FakeResponse:
    def __init__(self, content: Any) -> None:
        self.content = content


class FakeEmbedder:
    """Deterministic embedder double for failure-injection tests."""

    def __init__(self, dimension: int = 384) -> None:
        self.dimension = dimension
        self.fail = False
        self.encode_calls = 0

    def encode(self, texts: Sequence[str], *, batch_size: int = 32) -> Any:
        import numpy as np

        self.encode_calls += 1
        if self.fail:
            from src.errors import EmbeddingError

            raise EmbeddingError("embedding boom", code="embedding_error")
        vectors = np.zeros((len(list(texts)), self.dimension), dtype=np.float32)
        vectors[:, 0] = 1.0
        return vectors
