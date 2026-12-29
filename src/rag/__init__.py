"""Grounded RAG: prompts, providers, citations and the answer pipeline."""

from src.rag.citations import (
    build_excerpt,
    citation_matches_retrieved,
    extract_citation_markers,
    resolve_citations,
    validate_answer_citations,
)
from src.rag.pipeline import (
    apply_evidence_gate,
    generate_answer,
    parse_provider_output,
)
from src.rag.prompts import (
    REFUSAL_MESSAGE,
    SYSTEM_PROMPT,
    SourceBlock,
    build_context,
    build_user_prompt,
    select_context,
)
from src.rag.providers import (
    GEMINI_PROVIDER_NAME,
    LLMProvider,
    MOCK_ANSWER_PREFIX,
    MOCK_DESCRIPTION,
    MOCK_PROVIDER_NAME,
    GeminiProvider,
    MockLLMProvider,
    classify_provider_exception,
    create_provider,
    gemini_availability,
    provider_label,
)

__all__ = [
    "GEMINI_PROVIDER_NAME",
    "LLMProvider",
    "MOCK_ANSWER_PREFIX",
    "MOCK_DESCRIPTION",
    "MOCK_PROVIDER_NAME",
    "REFUSAL_MESSAGE",
    "SYSTEM_PROMPT",
    "GeminiProvider",
    "MockLLMProvider",
    "SourceBlock",
    "apply_evidence_gate",
    "build_context",
    "build_excerpt",
    "build_user_prompt",
    "citation_matches_retrieved",
    "classify_provider_exception",
    "create_provider",
    "extract_citation_markers",
    "gemini_availability",
    "generate_answer",
    "parse_provider_output",
    "provider_label",
    "resolve_citations",
    "select_context",
    "validate_answer_citations",
]
