"""LLM provider adapters: deterministic extractive mock and configurable Gemini.

Design rules
------------
* Default provider is ``mock`` (offline, deterministic, extractive). It is
  explicitly labelled and is **not** a generative model.
* ``gemini`` is only constructed when ``ALLOW_CLOUD_CONTEXT=true`` and an API
  key is configured. Cloud context is off by default.
* Transient Gemini failures (429, timeout, 5xx) are retried a bounded number of
  times; auth/permission errors are never retried.
* API keys are never logged, returned in error messages or included in repr.
"""

from __future__ import annotations

import html
import json
import re
import time
from abc import ABC, abstractmethod
from typing import Any, Callable, Sequence

from src.config import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_MAX_OUTPUT_TOKENS,
    DEFAULT_MAX_RETRIES,
    DEFAULT_REQUEST_TIMEOUT_SECONDS,
    DEFAULT_RETRY_BACKOFF_SECONDS,
    Settings,
)
from src.errors import ProviderConfigurationError, ProviderError

MOCK_PROVIDER_NAME = "mock"
GEMINI_PROVIDER_NAME = "gemini"
MOCK_ANSWER_PREFIX = "Mock extractive answer (deterministic; not a generative model): "
MOCK_DESCRIPTION = (
    "Deterministic extractive mock: selects sentences from retrieved evidence "
    "only. It is not a generative model and its answers are not a substitute "
    "for live LLM quality evaluation."
)

# Up to four evidence sentences (bounded at 700 characters) so cross-document
# questions can draw one supporting sentence from each of two sources.
_MAX_MOCK_SENTENCES = 4
_MAX_MOCK_ANSWER_CHARS = 700


class LLMProvider(ABC):
    """Provider interface required by the RAG pipeline."""

    name: str = "base"
    requires_cloud_context: bool = False
    is_generative: bool = False
    is_mock: bool = False

    @abstractmethod
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Return raw model output (expected to be a JSON object string)."""


# ---------------------------------------------------------------------------
# Deterministic extractive mock
# ---------------------------------------------------------------------------

_WORD_RE = re.compile(r"[a-z0-9]+")
_SOURCE_BLOCK_RE = re.compile(
    r'<source id="(S\d+)" filename="([^"]*)" page="(\d+)">\n(.*?)\n</source>',
    re.DOTALL,
)
_QUESTION_RE = re.compile(r"<question>\n(.*?)\n</question>", re.DOTALL)
# Split only after terminal punctuation followed by an uppercase/quote/paren so
# decimals ("0.50"), abbreviations ("p.m.") and wrapped lines stay intact.
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'(])")
_TERMINAL_RE = re.compile(r"[.!?][\"')\]]?$")
# Questions that ask for a quantity are best answered by a sentence that
# actually states a number ("how much", "how many", "how long", ...).
_QUANTITATIVE_RE = re.compile(
    r"\bhow\s+(?:much|many|long|far|old|often|tall|big|large|high|low)\b"
    r"|\bwhat\s+(?:percentage|percent)\b"
)

# Generic question/framing words that carry no lookup value for extraction.
_STOPWORDS = frozenset(
    """a an the and or but if then than that this these those of in on at to for from by
    with about as into over under after before between during per via also not no any all
    each both more most other some such only own same so too very just is are was were be
    been being am do does did doing done can could should would will shall may might must
    has have had having i you he she it we they them their our your its his her there here
    when where why how what which who whom whose please according provided document
    documents context based using use used compare comparison describe explain list state
    give name tell summarize summary mention mentioned says say states stated report reports
    guide handbook policy agreement regarding respectively many much long often at once
    does do""".split()
)


def _words(text: str) -> list[str]:
    return _WORD_RE.findall((text or "").lower())


def _stem(token: str) -> str:
    """Very small, deterministic suffix stripper (mock-only, not linguistic)."""
    t = token
    if len(t) > 4 and t.endswith("ies"):
        t = t[:-3] + "y"
    elif (
        len(t) > 3
        and t.endswith("s")
        and not t.endswith(("ss", "us", "is"))
    ):
        t = t[:-1]
    if len(t) > 5 and t.endswith("ing"):
        t = t[:-3]
    elif len(t) > 4 and t.endswith("ed"):
        t = t[:-2]
    return t


def extract_content_terms(question: str) -> list[str]:
    """Lowercase content words of a question, stopwords removed, order kept."""
    terms: list[str] = []
    seen: set[str] = set()
    for word in _words(question):
        if word in _STOPWORDS:
            continue
        if len(word) < 2 and not word.isdigit():
            continue
        if word not in seen:
            seen.add(word)
            terms.append(word)
    return terms


def _parse_source_blocks(user_prompt: str) -> list[tuple[str, str, int, str]]:
    blocks: list[tuple[str, str, int, str]] = []
    for match in _SOURCE_BLOCK_RE.finditer(user_prompt or ""):
        source_id, filename, page, escaped_text = match.groups()
        blocks.append(
            (source_id, html.unescape(filename), int(page), html.unescape(escaped_text))
        )
    return blocks


def _parse_question(user_prompt: str) -> str:
    match = _QUESTION_RE.search(user_prompt or "")
    return html.unescape(match.group(1)) if match else ""


def _strip_leading_heading(text: str) -> str:
    """Drop a title line such as ``"Policy - Fines and Fees"`` from a page block.

    Only a short first line containing ``" - "`` without terminal punctuation
    is treated as a heading. Keeping headings out of the sentence pool stops
    them from masquerading as answers (they list question terms but state no
    facts).
    """
    first, separator, rest = (text or "").partition("\n")
    first = first.strip()
    rest = rest.strip()
    if (
        separator
        and rest
        and first
        and len(first) <= 100
        and " - " in first
        and not _TERMINAL_RE.search(first)
    ):
        return rest
    return text or ""


def _split_sentences(text: str) -> list[str]:
    collapsed = " ".join((text or "").split())
    if not collapsed:
        return []
    parts = [part.strip() for part in _SENTENCE_SPLIT_RE.split(collapsed)]
    return [part for part in parts if part]


def _insufficient_json() -> str:
    return json.dumps(
        {"status": "insufficient_evidence", "answer": "", "evidence_ids": []},
        ensure_ascii=True,
    )


class MockLLMProvider(LLMProvider):
    """Deterministic, offline, extractive provider used as the default mode.

    It reads the bounded ``<source>`` blocks from the user prompt and returns
    an extractive answer made of verbatim evidence sentences with ``[S#]``
    citations. It refuses (``insufficient_evidence``) whenever any content
    term of the question is absent from the supplied evidence or no supporting
    sentence exists. It is explicitly labelled and never calls the network.
    """

    name = MOCK_PROVIDER_NAME
    requires_cloud_context = False
    is_generative = False
    is_mock = True

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        # system_prompt is intentionally unused: the mock is not an LLM.
        del system_prompt
        blocks = _parse_source_blocks(user_prompt)
        question = _parse_question(user_prompt)
        term_stems: list[str] = []
        for term in extract_content_terms(question):
            stem = _stem(term)
            if stem not in term_stems:
                term_stems.append(stem)
        if not blocks or not term_stems:
            return _insufficient_json()

        evidence_stems = {
            _stem(word) for _, _, _, text in blocks for word in _words(text)
        }
        # Conservative gate: every content term must appear in the evidence.
        if any(stem not in evidence_stems for stem in term_stems):
            return _insufficient_json()

        quantitative = bool(_QUANTITATIVE_RE.search(question.lower()))
        wanted = set(term_stems)
        candidates: list[dict[str, Any]] = []
        order = 0
        for source_id, _filename, _page, text in blocks:
            sentences = _split_sentences(_strip_leading_heading(text))
            # Ignore heading-like fragments (no terminal punctuation) when the
            # block also contains complete sentences.
            complete = [s for s in sentences if _TERMINAL_RE.search(s)]
            for sentence in complete or sentences:
                sentence_stems = {_stem(word) for word in _words(sentence)}
                covered = wanted & sentence_stems
                if covered:
                    candidates.append(
                        {
                            "order": order,
                            "sid": source_id,
                            "sentence": sentence,
                            "covered": covered,
                            "has_digit": any(ch.isdigit() for ch in sentence),
                        }
                    )
                order += 1
        if not candidates:
            return _insufficient_json()

        # Greedy set cover over question terms, preferring earlier evidence.
        # For quantitative questions, numeric sentences are used first so a
        # nearby sentence that merely mentions the topic cannot crowd out the
        # sentence that actually states the amount.
        uncovered = set(wanted)
        chosen: list[tuple[int, str, str]] = []
        chosen_orders: set[int] = set()
        total_chars = 0
        digit_only = quantitative and any(c["has_digit"] for c in candidates)
        while uncovered and len(chosen) < _MAX_MOCK_SENTENCES:
            best: dict[str, Any] | None = None
            best_key: tuple[int, int, int] | None = None
            for candidate in candidates:
                if candidate["order"] in chosen_orders:
                    continue
                if digit_only and not candidate["has_digit"]:
                    continue
                gain = len(candidate["covered"] & uncovered)
                if gain <= 0:
                    continue
                # Tie-breaks: prefer the sentence that is more on-topic overall
                # (covers more question terms), then the earlier evidence.
                key = (gain, len(candidate["covered"]), -candidate["order"])
                if best_key is None or key > best_key:
                    best, best_key = candidate, key
            if best is None:
                if digit_only:
                    # Numeric sentences exhausted their coverage; allow plain
                    # sentences to cover any remaining question terms.
                    digit_only = False
                    continue
                break
            sentence = best["sentence"]
            if total_chars + len(sentence) > _MAX_MOCK_ANSWER_CHARS:
                if chosen:
                    break
                sentence = sentence[: _MAX_MOCK_ANSWER_CHARS - 1].rstrip() + "\u2026"
            chosen.append((best["order"], best["sid"], sentence))
            chosen_orders.add(best["order"])
            uncovered -= best["covered"]
            total_chars += len(sentence)

        if not chosen:
            return _insufficient_json()
        chosen.sort(key=lambda item: item[0])
        parts: list[str] = []
        used_ids: list[str] = []
        for _order, source_id, sentence in chosen:
            parts.append(f"{sentence} [{source_id}]")
            if source_id not in used_ids:
                used_ids.append(source_id)
        answer = MOCK_ANSWER_PREFIX + " ".join(parts)
        return json.dumps(
            {"status": "answered", "answer": answer, "evidence_ids": used_ids},
            ensure_ascii=True,
        )


# ---------------------------------------------------------------------------
# Gemini adapter (live provider, gated by configuration + consent)
# ---------------------------------------------------------------------------


def _status_code_from_exception(exc: BaseException) -> int | None:
    for attr in ("status_code", "http_status", "code"):
        value = getattr(exc, attr, None)
        if isinstance(value, int):
            return value
        nested = getattr(value, "value", None)
        if isinstance(nested, int):
            return nested
    response = getattr(exc, "response", None)
    status = getattr(response, "status_code", None)
    if isinstance(status, int):
        return status
    return None


def classify_provider_exception(exc: BaseException) -> ProviderError:
    """Map an arbitrary provider exception to a safe, typed ``ProviderError``.

    Raw exception text is inspected only for classification and is never
    copied into the returned message, so credentials and request payloads
    cannot leak through error strings.
    """
    if isinstance(exc, ProviderError):
        return exc
    status = _status_code_from_exception(exc)
    name = type(exc).__name__.lower()
    text = str(exc).lower()
    haystack = f"{name} {text}"

    if status in (401, 403) or any(
        marker in haystack
        for marker in (
            "api key not valid",
            "api_key_invalid",
            "invalid api key",
            "unauthenticated",
            "permission denied",
            "permissiondenied",
            "forbidden",
            "authenticationerror",
        )
    ):
        return ProviderError(
            "Gemini rejected the API credentials or permissions. Check "
            "GEMINI_API_KEY and that the Generative Language API is enabled, "
            "or switch to Mock mode.",
            code="provider_auth_error",
            retryable=False,
            status_code=status,
        )
    if status == 429 or any(
        marker in haystack
        for marker in (
            "resource_exhausted",
            "resource exhausted",
            "resourceexhausted",
            "rate limit",
            "ratelimit",
            "too many requests",
            "toomanyrequests",
            "quota",
        )
    ):
        return ProviderError(
            "Gemini rate limit or free-tier quota was reached. Wait and retry, "
            "or switch to Mock mode.",
            code="provider_rate_limited",
            retryable=True,
            status_code=status,
        )
    if isinstance(exc, (TimeoutError,)) or any(
        marker in haystack
        for marker in ("timeout", "timed out", "deadline exceeded", "deadlineexceeded")
    ):
        return ProviderError(
            "Gemini did not respond in time. Try again, or switch to Mock mode.",
            code="provider_timeout",
            retryable=True,
            status_code=status,
        )
    if (status is not None and 500 <= status <= 599) or any(
        marker in haystack
        for marker in (
            "service unavailable",
            "serviceunavailable",
            "internal server error",
            "internalservererror",
            "internal error",
            "internalerror",
            "bad gateway",
            "overloaded",
            "connection error",
            "connectionerror",
            "connecterror",
            "apiconnectionerror",
            "temporarily unavailable",
        )
    ):
        return ProviderError(
            "Gemini is temporarily unavailable. Try again shortly, or switch "
            "to Mock mode.",
            code="provider_unavailable",
            retryable=True,
            status_code=status,
        )
    return ProviderError(
        "The Gemini request failed. Try again, or switch to Mock mode.",
        code="provider_error",
        retryable=False,
        status_code=status,
    )


class GeminiProvider(LLMProvider):
    """Configurable Gemini adapter built on ``langchain-google-genai``."""

    name = GEMINI_PROVIDER_NAME
    requires_cloud_context = True
    is_generative = True
    is_mock = False

    def __init__(
        self,
        *,
        api_key: str,
        model: str = DEFAULT_GEMINI_MODEL,
        timeout_seconds: float = DEFAULT_REQUEST_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        backoff_seconds: float = DEFAULT_RETRY_BACKOFF_SECONDS,
        max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS,
        sleep_fn: Callable[[float], None] = time.sleep,
        chat_model: Any | None = None,
    ) -> None:
        if not api_key or not api_key.strip():
            raise ProviderConfigurationError(
                "Gemini API key is not configured.", code="provider_not_configured"
            )
        self._api_key = api_key.strip()  # stored only; never logged or formatted
        self.model = model
        self._timeout_seconds = timeout_seconds
        self._max_retries = max(0, int(max_retries))
        self._backoff_seconds = max(0.0, float(backoff_seconds))
        self._max_output_tokens = max_output_tokens
        self._sleep = sleep_fn
        self._chat_model = chat_model
        self._client: Any | None = chat_model

    def __repr__(self) -> str:  # never include the key
        return f"GeminiProvider(model={self.model!r}, max_retries={self._max_retries})"

    @property
    def timeout_seconds(self) -> float:
        return self._timeout_seconds

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
        except Exception as exc:
            raise ProviderConfigurationError(
                "The Gemini client library is not available. Reinstall "
                "requirements.txt or switch to Mock mode.",
                code="provider_not_configured",
            ) from exc
        try:
            self._client = ChatGoogleGenerativeAI(
                model=self.model,
                google_api_key=self._api_key,
                temperature=0.0,
                max_output_tokens=self._max_output_tokens,
                timeout=self._timeout_seconds,
                max_retries=0,  # retries are bounded and handled below
            )
        except Exception as exc:
            raise ProviderConfigurationError(
                "The Gemini client could not be initialised. Check GEMINI_MODEL "
                "and GEMINI_API_KEY, or switch to Mock mode.",
                code="provider_not_configured",
            ) from exc
        return self._client

    @staticmethod
    def _extract_text(response: Any) -> str:
        content = getattr(response, "content", response)
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            pieces: list[str] = []
            for part in content:
                if isinstance(part, str):
                    pieces.append(part)
                elif isinstance(part, dict) and isinstance(part.get("text"), str):
                    pieces.append(part["text"])
                else:
                    text_value = getattr(part, "text", None)
                    if isinstance(text_value, str):
                        pieces.append(text_value)
            return "".join(pieces)
        raise ProviderError(
            "Gemini returned an unexpected response format.",
            code="provider_error",
            retryable=False,
        )

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        client = self._get_client()
        try:
            from langchain_core.messages import HumanMessage, SystemMessage
        except Exception as exc:  # pragma: no cover - dependency issue
            raise ProviderConfigurationError(
                "LangChain message types are unavailable.", code="provider_not_configured"
            ) from exc
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ]
        attempts = 1 + self._max_retries
        last_error: ProviderError | None = None
        for attempt in range(attempts):
            try:
                response = client.invoke(messages)
                return self._extract_text(response)
            except Exception as exc:  # classify everything; never echo raw text
                error = classify_provider_exception(exc)
                last_error = error
                if not error.retryable or attempt >= attempts - 1:
                    raise error from None
                delay = self._backoff_seconds * (2**attempt)
                if delay > 0:
                    self._sleep(delay)
        if last_error is not None:  # pragma: no cover - loop always raises
            raise last_error
        raise ProviderError("The Gemini request failed.", code="provider_error")


# ---------------------------------------------------------------------------
# Factory and availability helpers
# ---------------------------------------------------------------------------


def create_provider(settings: Settings) -> LLMProvider:
    """Create the configured provider or raise ``ProviderConfigurationError``."""
    provider = settings.provider_name
    if provider == MOCK_PROVIDER_NAME:
        return MockLLMProvider()
    if provider == GEMINI_PROVIDER_NAME:
        if not settings.allow_cloud_context:
            raise ProviderConfigurationError(
                "Gemini is disabled because ALLOW_CLOUD_CONTEXT is false. Remote "
                "context is off by default; enable it only for public or "
                "synthetic PDFs.",
                code="cloud_context_disabled",
            )
        if not settings.gemini_key_configured:
            raise ProviderConfigurationError(
                "Gemini is selected but GEMINI_API_KEY is not configured. Add it "
                "to your local environment or switch to Mock mode.",
                code="provider_not_configured",
            )
        return GeminiProvider(
            api_key=settings.gemini_api_key or "",
            model=settings.gemini_model,
            timeout_seconds=settings.request_timeout_seconds,
            max_retries=settings.max_retries,
            backoff_seconds=settings.retry_backoff_seconds,
            max_output_tokens=settings.max_output_tokens,
        )
    raise ProviderConfigurationError(
        f"Unknown LLM_PROVIDER '{provider}'. Supported values: mock, gemini.",
        code="invalid_provider",
    )


def gemini_availability(settings: Settings) -> dict[str, Any]:
    """Report whether the live Gemini provider is configured (no network call)."""
    reasons = settings.gemini_block_reasons()
    return {
        "provider": GEMINI_PROVIDER_NAME,
        "configured": settings.gemini_configured,
        "key_configured": settings.gemini_key_configured,
        "cloud_context_allowed": settings.allow_cloud_context,
        "model": settings.gemini_model,
        "blocked_reasons": reasons,
    }


def provider_label(provider: LLMProvider) -> str:
    """Short human-readable label that clearly distinguishes mock vs live."""
    if getattr(provider, "is_mock", False) or provider.name == MOCK_PROVIDER_NAME:
        return "Mock (extractive, offline - not a generative model)"
    if provider.name == GEMINI_PROVIDER_NAME:
        return "Gemini (live generative model)"
    return f"{provider.name} (external provider)"


__all__ = [
    "GEMINI_PROVIDER_NAME",
    "LLMProvider",
    "MOCK_ANSWER_PREFIX",
    "MOCK_DESCRIPTION",
    "MOCK_PROVIDER_NAME",
    "GeminiProvider",
    "MockLLMProvider",
    "classify_provider_exception",
    "create_provider",
    "extract_content_terms",
    "gemini_availability",
    "provider_label",
]
