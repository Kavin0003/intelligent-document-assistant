"""Grounded RAG pipeline: evidence gate -> bounded prompt -> validate -> cite.

Flow (per ``PROJECT_PLAN.md``):
question -> (retrieval happens in the session) -> evidence gate -> optional
cloud gate -> bounded untrusted context -> provider -> structured output
validation -> citation validation/resolution -> ``AnswerResult``.
"""

from __future__ import annotations

import json
import math
from typing import Any, Literal, Sequence

from pydantic import BaseModel, ConfigDict

from src.config import Settings
from src.errors import (
    CitationValidationError,
    InvalidProviderOutputError,
    ProviderError,
)
from src.rag.citations import resolve_citations, validate_answer_citations
from src.rag.prompts import (
    REFUSAL_MESSAGE,
    SYSTEM_PROMPT,
    build_user_prompt,
    select_context,
)
from src.rag.providers import LLMProvider
from src.schemas import AnswerResult, RetrievedChunk

MAX_ANSWER_CHARS = 6000


class _ProviderOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    status: Literal["answered", "insufficient_evidence"]
    answer: str
    evidence_ids: list[str]


def _error(message: str, code: str) -> AnswerResult:
    return AnswerResult(status="error", answer=message, citations=[], error_code=code)


def _refusal(code: str | None) -> AnswerResult:
    return AnswerResult(
        status="insufficient_evidence",
        answer=REFUSAL_MESSAGE,
        citations=[],
        error_code=code,
    )


def _strip_code_fence(raw: str) -> str:
    """Tolerate a single surrounding markdown code fence, nothing else."""
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def parse_provider_output(raw: Any) -> _ProviderOutput:
    """Parse and strictly validate the provider's structured output.

    Accepts a JSON object (optionally wrapped in one markdown code fence) with
    exactly the required semantics: ``status`` in {answered, insufficient_evidence},
    string ``answer`` and list-of-string ``evidence_ids``. Extra keys are
    ignored; everything else raises ``InvalidProviderOutputError``.
    """
    if not isinstance(raw, str) or not raw.strip():
        raise InvalidProviderOutputError(
            "The provider returned an empty response. The answer was rejected.",
            code="invalid_provider_output",
        )
    try:
        data = json.loads(_strip_code_fence(raw))
    except (json.JSONDecodeError, ValueError):
        raise InvalidProviderOutputError(
            "The provider returned malformed output (not valid JSON). The "
            "answer was rejected.",
            code="invalid_provider_output",
        ) from None
    if not isinstance(data, dict):
        raise InvalidProviderOutputError(
            "The provider output must be a JSON object. The answer was rejected.",
            code="invalid_provider_output",
        )
    missing = [key for key in ("status", "answer", "evidence_ids") if key not in data]
    if missing:
        raise InvalidProviderOutputError(
            "The provider output is missing required fields: "
            f"{', '.join(missing)}. The answer was rejected.",
            code="invalid_provider_output",
        )
    status = data["status"]
    answer = data["answer"]
    evidence_ids = data["evidence_ids"]
    if status not in ("answered", "insufficient_evidence"):
        raise InvalidProviderOutputError(
            "The provider returned an unsupported status value. The answer was "
            "rejected.",
            code="invalid_provider_output",
        )
    if not isinstance(answer, str):
        raise InvalidProviderOutputError(
            "The provider output field 'answer' must be a string. The answer "
            "was rejected.",
            code="invalid_provider_output",
        )
    if not isinstance(evidence_ids, list) or any(
        not isinstance(item, str) for item in evidence_ids
    ):
        raise InvalidProviderOutputError(
            "The provider output field 'evidence_ids' must be a list of strings. "
            "The answer was rejected.",
            code="invalid_provider_output",
        )
    if len(answer) > MAX_ANSWER_CHARS:
        raise InvalidProviderOutputError(
            "The provider answer exceeded the maximum allowed length and was "
            "rejected.",
            code="invalid_provider_output",
        )
    return _ProviderOutput(
        status=status, answer=answer, evidence_ids=list(evidence_ids)
    )


def apply_evidence_gate(
    evidence: Sequence[RetrievedChunk] | None, settings: Settings
) -> list[RetrievedChunk]:
    """Filter retrieved chunks by similarity threshold, dedupe, cap at top_k."""
    ordered = sorted(
        (item for item in (evidence or []) if math.isfinite(item.score)),
        key=lambda item: item.score,
        reverse=True,
    )
    gated: list[RetrievedChunk] = []
    seen: set[str] = set()
    for item in ordered:
        if item.score < settings.similarity_threshold:
            continue
        chunk_id = item.chunk.chunk_id
        if chunk_id in seen:
            continue
        seen.add(chunk_id)
        gated.append(item)
        if len(gated) >= settings.top_k:
            break
    return gated


def generate_answer(
    question: str,
    evidence: list[RetrievedChunk],
    provider: LLMProvider,
    *,
    settings: Settings | None = None,
    cloud_consent: bool = False,
) -> AnswerResult:
    """Produce a validated, cited ``AnswerResult`` from retrieved evidence.

    ``evidence`` may contain all top-k candidates; this function applies the
    similarity threshold gate. The provider is never called when the question
    is invalid, no candidate passes the gate, or cloud use is not permitted.
    """
    cfg = settings or Settings()

    # 1. Question validation -------------------------------------------------
    if not isinstance(question, str) or not question.strip():
        return _error("Please enter a question.", "empty_question")
    clean_question = question.strip()
    if len(clean_question) > cfg.max_question_chars:
        return _error(
            f"Your question is too long ({len(clean_question)} characters). The "
            f"limit is {cfg.max_question_chars} characters.",
            "question_too_long",
        )

    # 2. Evidence gate (no relevant evidence -> no provider call) -----------
    gated = apply_evidence_gate(evidence, cfg)
    if not gated:
        return _refusal("insufficient_evidence")

    # 3. Cloud gate (remote context off or no session consent -> no call) ----
    if getattr(provider, "requires_cloud_context", False):
        if not cfg.allow_cloud_context or not cloud_consent:
            return _error(
                "Live provider calls are disabled: remote context is off "
                "(ALLOW_CLOUD_CONTEXT=false) or cloud consent was not granted for "
                "this session. No document text was sent. Switch to Mock mode, or "
                "explicitly enable cloud context for public/synthetic documents only.",
                "cloud_context_disabled",
            )

    # 4. Bounded untrusted context -------------------------------------------
    blocks = select_context(gated, cfg.max_context_chars)
    if not blocks:
        return _refusal("insufficient_evidence")
    user_prompt = build_user_prompt(clean_question, blocks)

    # 5. Provider call (bounded retries handled inside the adapter) ----------
    try:
        raw = provider.generate(SYSTEM_PROMPT, user_prompt)
    except ProviderError as exc:
        return _error(exc.user_message(), exc.code)
    except Exception:
        # Unexpected provider bug: never expose raw exception text (secrets).
        return _error(
            "The language model provider failed unexpectedly. No answer was "
            "generated; please try again or switch to Mock mode.",
            "provider_error",
        )

    # 6. Structured output validation ----------------------------------------
    try:
        parsed = parse_provider_output(raw)
    except InvalidProviderOutputError as exc:
        return _error(exc.message, exc.code)

    if parsed.status == "insufficient_evidence":
        return _refusal(None)

    # 7. Citation validation and metadata-only resolution -------------------
    answer_text = parsed.answer.strip()
    sources = {block.source_id: block.retrieved for block in blocks}
    try:
        cited_ids = validate_answer_citations(
            answer_text, parsed.evidence_ids, sources.keys()
        )
        citations = resolve_citations(cited_ids, sources)
    except CitationValidationError as exc:
        return _error(exc.message, exc.code)

    return AnswerResult(
        status="answered", answer=answer_text, citations=citations, error_code=None
    )


__all__ = [
    "MAX_ANSWER_CHARS",
    "apply_evidence_gate",
    "generate_answer",
    "parse_provider_output",
]
