"""Central configuration and documented defaults.

All defaults mirror ``PROJECT_PLAN.md``. Values may be overridden through
environment variables (or a project-local ``.env`` file, which is git-ignored).
Secrets are never logged or included in ``repr``/``str`` output.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

from dotenv import load_dotenv

from src.errors import ConfigError

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"

# --- Fixed plan defaults -----------------------------------------------------
EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIMENSION = 384
CHUNK_SIZE = 800
CHUNK_OVERLAP = 120
TOP_K = 5
MAX_CONTEXT_CHARS = 6000
MAX_PDFS_PER_SESSION = 5
MAX_PDF_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_PDF_PAGES = 100
MAX_QUESTION_CHARS = 1000

# --- Provider defaults -------------------------------------------------------
DEFAULT_LLM_PROVIDER = "mock"
DEFAULT_ALLOW_CLOUD_CONTEXT = False
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
DEFAULT_REQUEST_TIMEOUT_SECONDS = 30.0
DEFAULT_MAX_RETRIES = 2  # bounded: at most 1 + MAX_RETRIES attempts
DEFAULT_RETRY_BACKOFF_SECONDS = 1.0
DEFAULT_MAX_OUTPUT_TOKENS = 1024

# Similarity threshold for the evidence gate (cosine similarity on normalized
# embeddings). Calibrated on the 10 development questions ONLY; see
# evaluation/results/calibration.json. This is a proposed default, not a
# measured optimum, and was never tuned on the frozen test set.
DEFAULT_SIMILARITY_THRESHOLD = 0.39

_TRUE_VALUES = {"1", "true", "yes", "on"}
_FALSE_VALUES = {"0", "false", "no", "off"}


def _env_str(env: Mapping[str, str], key: str, default: str) -> str:
    value = env.get(key)
    if value is None or not value.strip():
        return default
    return value.strip()


def _env_bool(env: Mapping[str, str], key: str, default: bool) -> bool:
    value = env.get(key)
    if value is None or not value.strip():
        return default
    normalized = value.strip().lower()
    if normalized in _TRUE_VALUES:
        return True
    if normalized in _FALSE_VALUES:
        return False
    raise ConfigError(
        f"Invalid boolean for {key}. Use true or false.", code="invalid_configuration"
    )


def _env_int(
    env: Mapping[str, str], key: str, default: int, *, minimum: int, maximum: int
) -> int:
    value = env.get(key)
    if value is None or not value.strip():
        return default
    try:
        parsed = int(value.strip())
    except ValueError as exc:
        raise ConfigError(
            f"Invalid integer for {key}.", code="invalid_configuration"
        ) from exc
    if not minimum <= parsed <= maximum:
        raise ConfigError(
            f"{key} must be between {minimum} and {maximum}.",
            code="invalid_configuration",
        )
    return parsed


def _env_float(
    env: Mapping[str, str],
    key: str,
    default: float,
    *,
    minimum: float,
    maximum: float,
) -> float:
    value = env.get(key)
    if value is None or not value.strip():
        return default
    try:
        parsed = float(value.strip())
    except ValueError as exc:
        raise ConfigError(
            f"Invalid number for {key}.", code="invalid_configuration"
        ) from exc
    if parsed != parsed or not minimum <= parsed <= maximum:  # NaN or out of range
        raise ConfigError(
            f"{key} must be between {minimum} and {maximum}.",
            code="invalid_configuration",
        )
    return parsed


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings for one application/session configuration."""

    embedding_model_name: str = EMBEDDING_MODEL_NAME
    embedding_dimension: int = EMBEDDING_DIMENSION
    chunk_size: int = CHUNK_SIZE
    chunk_overlap: int = CHUNK_OVERLAP
    top_k: int = TOP_K
    max_context_chars: int = MAX_CONTEXT_CHARS
    max_pdfs_per_session: int = MAX_PDFS_PER_SESSION
    max_pdf_bytes: int = MAX_PDF_BYTES
    max_pdf_pages: int = MAX_PDF_PAGES
    max_question_chars: int = MAX_QUESTION_CHARS
    similarity_threshold: float = DEFAULT_SIMILARITY_THRESHOLD
    llm_provider: str = DEFAULT_LLM_PROVIDER
    allow_cloud_context: bool = DEFAULT_ALLOW_CLOUD_CONTEXT
    # Secrets are excluded from repr so they cannot leak through logs/tracebacks.
    gemini_api_key: str | None = field(default=None, repr=False)
    gemini_model: str = DEFAULT_GEMINI_MODEL
    request_timeout_seconds: float = DEFAULT_REQUEST_TIMEOUT_SECONDS
    max_retries: int = DEFAULT_MAX_RETRIES
    retry_backoff_seconds: float = DEFAULT_RETRY_BACKOFF_SECONDS
    max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS

    # --- Derived helpers -----------------------------------------------------
    @property
    def provider_name(self) -> str:
        return self.llm_provider.strip().lower()

    @property
    def gemini_key_configured(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    @property
    def gemini_configured(self) -> bool:
        """True only when a key exists AND cloud context is explicitly allowed."""
        return self.gemini_key_configured and self.allow_cloud_context

    def gemini_block_reasons(self) -> list[str]:
        """Human-readable configuration gaps for the live Gemini provider.

        Only reports whether configuration is present; never returns key values.
        """
        reasons: list[str] = []
        if not self.gemini_key_configured:
            reasons.append("GEMINI_API_KEY is not configured in the environment.")
        if not self.allow_cloud_context:
            reasons.append(
                "ALLOW_CLOUD_CONTEXT is false; remote provider calls are disabled."
            )
        return reasons

    @classmethod
    def from_env(
        cls,
        env: Mapping[str, str] | None = None,
        *,
        load_env_file: bool = True,
    ) -> "Settings":
        """Build settings from an explicit mapping or the process environment.

        When ``env`` is ``None`` and ``load_env_file`` is true, a project-local
        ``.env`` file (if present) is loaded without overriding already-set
        process environment variables. No other credential files are read.
        """
        if env is None:
            if load_env_file and ENV_FILE.is_file():
                load_dotenv(ENV_FILE, override=False)
            env = os.environ

        provider = _env_str(env, "LLM_PROVIDER", DEFAULT_LLM_PROVIDER).lower()
        api_key = env.get("GEMINI_API_KEY")
        api_key = api_key.strip() if api_key and api_key.strip() else None

        settings = cls(
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
            top_k=TOP_K,
            max_context_chars=MAX_CONTEXT_CHARS,
            max_pdfs_per_session=MAX_PDFS_PER_SESSION,
            max_pdf_bytes=MAX_PDF_BYTES,
            max_pdf_pages=MAX_PDF_PAGES,
            max_question_chars=MAX_QUESTION_CHARS,
            similarity_threshold=_env_float(
                env,
                "SIMILARITY_THRESHOLD",
                DEFAULT_SIMILARITY_THRESHOLD,
                minimum=-1.0,
                maximum=1.0,
            ),
            llm_provider=provider,
            allow_cloud_context=_env_bool(
                env, "ALLOW_CLOUD_CONTEXT", DEFAULT_ALLOW_CLOUD_CONTEXT
            ),
            gemini_api_key=api_key,
            gemini_model=_env_str(env, "GEMINI_MODEL", DEFAULT_GEMINI_MODEL),
            request_timeout_seconds=_env_float(
                env,
                "REQUEST_TIMEOUT_SECONDS",
                DEFAULT_REQUEST_TIMEOUT_SECONDS,
                minimum=1.0,
                maximum=300.0,
            ),
            max_retries=_env_int(
                env, "MAX_RETRIES", DEFAULT_MAX_RETRIES, minimum=0, maximum=5
            ),
            retry_backoff_seconds=_env_float(
                env,
                "RETRY_BACKOFF_SECONDS",
                DEFAULT_RETRY_BACKOFF_SECONDS,
                minimum=0.0,
                maximum=30.0,
            ),
        )
        if settings.chunk_overlap >= settings.chunk_size:
            raise ConfigError(
                "CHUNK_OVERLAP must be smaller than CHUNK_SIZE.",
                code="invalid_configuration",
            )
        return settings


__all__ = [
    "CHUNK_OVERLAP",
    "CHUNK_SIZE",
    "DEFAULT_ALLOW_CLOUD_CONTEXT",
    "DEFAULT_GEMINI_MODEL",
    "DEFAULT_LLM_PROVIDER",
    "DEFAULT_MAX_RETRIES",
    "DEFAULT_REQUEST_TIMEOUT_SECONDS",
    "DEFAULT_RETRY_BACKOFF_SECONDS",
    "DEFAULT_SIMILARITY_THRESHOLD",
    "EMBEDDING_DIMENSION",
    "EMBEDDING_MODEL_NAME",
    "ENV_FILE",
    "MAX_CONTEXT_CHARS",
    "MAX_PDF_BYTES",
    "MAX_PDF_PAGES",
    "MAX_PDFS_PER_SESSION",
    "MAX_QUESTION_CHARS",
    "PROJECT_ROOT",
    "Settings",
    "TOP_K",
]
