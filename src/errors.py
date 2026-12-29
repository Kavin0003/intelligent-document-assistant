"""Typed, user-safe error hierarchy for the Intelligent Document Assistant.

Every error carries a stable machine-readable ``code`` and a user-facing
message. Messages must never contain secrets (API keys, credentials) or raw
provider payloads.
"""

from __future__ import annotations


class IDAError(Exception):
    """Base class for all controlled application errors."""

    default_code = "internal_error"

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code

    def user_message(self) -> str:
        return self.message

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.message


class ConfigError(IDAError):
    default_code = "configuration_error"


class DocumentValidationError(IDAError):
    default_code = "invalid_pdf"


class DocumentProcessingError(IDAError):
    default_code = "processing_error"


class EmbeddingError(IDAError):
    default_code = "embedding_error"


class RetrievalError(IDAError):
    default_code = "retrieval_error"


class ProviderError(IDAError):
    """Error raised by an LLM provider adapter.

    ``retryable`` marks transient failures (timeouts, rate limits, 5xx) that
    may succeed on a bounded retry. Auth/permission/configuration failures are
    never retried.
    """

    default_code = "provider_error"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        retryable: bool = False,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message, code=code)
        self.retryable = retryable
        self.status_code = status_code


class ProviderConfigurationError(ProviderError):
    default_code = "provider_not_configured"


class InvalidProviderOutputError(IDAError):
    default_code = "invalid_provider_output"


class CitationValidationError(InvalidProviderOutputError):
    default_code = "citation_validation_failed"


__all__ = [
    "CitationValidationError",
    "ConfigError",
    "DocumentProcessingError",
    "DocumentValidationError",
    "EmbeddingError",
    "IDAError",
    "InvalidProviderOutputError",
    "ProviderConfigurationError",
    "ProviderError",
    "RetrievalError",
]
