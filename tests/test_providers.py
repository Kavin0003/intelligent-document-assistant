"""Provider factory, configuration gates and Gemini adapter (fake chat model, no network)."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from src.config import Settings
from src.errors import ConfigError, ProviderConfigurationError, ProviderError
from src.rag.providers import (
    GEMINI_PROVIDER_NAME,
    MOCK_PROVIDER_NAME,
    GeminiProvider,
    MockLLMProvider,
    classify_provider_exception,
    create_provider,
    gemini_availability,
    provider_label,
)
from tests.helpers import FakeChatModel, FakeResponse


class FakeHttpError(Exception):
    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


def _gemini(model: FakeChatModel, **overrides) -> GeminiProvider:
    kwargs = dict(
        api_key="test-fake-key-not-real",
        model="gemini-test",
        timeout_seconds=5.0,
        max_retries=2,
        backoff_seconds=1.0,
        sleep_fn=lambda _seconds: None,
        chat_model=model,
    )
    kwargs.update(overrides)
    return GeminiProvider(**kwargs)


# ---------------------------------------------------------------------------
# Factory, gates and availability
# ---------------------------------------------------------------------------


def test_plan_defaults_are_mock_and_cloud_off() -> None:
    settings = Settings()
    assert settings.llm_provider == "mock"
    assert settings.allow_cloud_context is False
    assert settings.gemini_key_configured is False
    assert settings.gemini_configured is False
    assert settings.similarity_threshold == 0.39
    assert settings.top_k == 5
    assert settings.max_context_chars == 6000
    assert settings.chunk_size == 800 and settings.chunk_overlap == 120
    assert settings.max_pdfs_per_session == 5
    assert settings.max_pdf_bytes == 10 * 1024 * 1024
    assert settings.max_pdf_pages == 100
    assert settings.max_question_chars == 1000
    provider = create_provider(settings)
    assert isinstance(provider, MockLLMProvider)
    assert "not a generative model" in provider_label(provider)


def test_unknown_provider_is_rejected() -> None:
    with pytest.raises(ProviderConfigurationError) as excinfo:
        create_provider(replace(Settings(), llm_provider="openai"))
    assert excinfo.value.code == "invalid_provider"
    assert excinfo.value.retryable is False


def test_gemini_requires_cloud_context_then_key() -> None:
    with pytest.raises(ProviderConfigurationError) as excinfo:
        create_provider(replace(Settings(), llm_provider="gemini"))
    assert excinfo.value.code == "cloud_context_disabled"
    assert "ALLOW_CLOUD_CONTEXT" in excinfo.value.message

    # Cloud allowed but no key configured.
    with pytest.raises(ProviderConfigurationError) as excinfo:
        create_provider(
            replace(Settings(), llm_provider="gemini", allow_cloud_context=True, gemini_api_key=None)
        )
    assert excinfo.value.code == "provider_not_configured"
    assert "GEMINI_API_KEY" in excinfo.value.message

    # Both gates satisfied: adapter constructed; no network call is made here.
    provider = create_provider(
        replace(
            Settings(),
            llm_provider="gemini",
            allow_cloud_context=True,
            gemini_api_key="test-fake-key-not-real",
            gemini_model="gemini-test",
        )
    )
    assert isinstance(provider, GeminiProvider)
    assert provider.name == GEMINI_PROVIDER_NAME
    assert provider.requires_cloud_context is True and provider.is_generative is True
    assert "live generative model" in provider_label(provider)
    assert "test-fake-key-not-real" not in repr(provider)
    assert "test-fake-key-not-real" not in str(provider)


def test_gemini_availability_reports_reasons_but_never_the_key() -> None:
    default = gemini_availability(Settings())
    assert default["configured"] is False
    assert default["key_configured"] is False
    assert default["cloud_context_allowed"] is False
    assert len(default["blocked_reasons"]) == 2
    assert any("GEMINI_API_KEY" in r for r in default["blocked_reasons"])
    assert any("ALLOW_CLOUD_CONTEXT" in r for r in default["blocked_reasons"])

    secret = "AIzaSy-FAKE-TEST-SECRET-0000000000"
    configured = gemini_availability(
        Settings(allow_cloud_context=True, gemini_api_key=secret, gemini_model="gemini-x")
    )
    assert configured["configured"] is True
    assert configured["key_configured"] is True
    assert configured["blocked_reasons"] == []
    assert configured["model"] == "gemini-x"
    assert secret not in json.dumps(configured)


def test_provider_label_distinguishes_mock_from_live() -> None:
    mock_label = provider_label(MockLLMProvider())
    live_label = provider_label(GeminiProvider(api_key="test-fake-key-not-real"))
    assert "mock" in mock_label.lower()
    assert "not a generative model" in mock_label.lower()
    assert "gemini" in live_label.lower() and "live" in live_label.lower()
    assert "not a generative model" not in live_label.lower()


# ---------------------------------------------------------------------------
# Settings.from_env parsing
# ---------------------------------------------------------------------------


def test_settings_from_env_defaults_with_explicit_mapping() -> None:
    settings = Settings.from_env({}, load_env_file=False)
    assert settings.llm_provider == "mock"
    assert settings.allow_cloud_context is False
    assert settings.gemini_api_key is None
    assert settings.similarity_threshold == 0.39
    assert settings.max_retries == 2
    assert settings.gemini_model == "gemini-2.5-flash"


def test_settings_from_env_parses_overrides_and_hides_key() -> None:
    secret = "AIzaSy-FAKE-ENV-KEY-1111111111"
    settings = Settings.from_env(
        {
            "LLM_PROVIDER": " Gemini ",
            "ALLOW_CLOUD_CONTEXT": "Yes",
            "GEMINI_API_KEY": f"  {secret}  ",
            "GEMINI_MODEL": "gemini-custom",
            "SIMILARITY_THRESHOLD": "0.42",
            "MAX_RETRIES": "0",
            "REQUEST_TIMEOUT_SECONDS": "12.5",
            "RETRY_BACKOFF_SECONDS": "0.25",
        },
        load_env_file=False,
    )
    assert settings.provider_name == "gemini"
    assert settings.allow_cloud_context is True
    assert settings.gemini_api_key == secret
    assert settings.gemini_model == "gemini-custom"
    assert settings.similarity_threshold == 0.42
    assert settings.max_retries == 0
    assert settings.request_timeout_seconds == 12.5
    assert settings.retry_backoff_seconds == 0.25
    assert secret not in repr(settings)
    assert secret not in str(settings)


@pytest.mark.parametrize(
    "env",
    [
        {"ALLOW_CLOUD_CONTEXT": "maybe"},
        {"SIMILARITY_THRESHOLD": "not-a-number"},
        {"SIMILARITY_THRESHOLD": "1.5"},
        {"SIMILARITY_THRESHOLD": "-1.5"},
        {"MAX_RETRIES": "six"},
        {"MAX_RETRIES": "99"},
        {"MAX_RETRIES": "-1"},
        {"REQUEST_TIMEOUT_SECONDS": "0"},
        {"REQUEST_TIMEOUT_SECONDS": "nan"},
    ],
)
def test_settings_from_env_rejects_invalid_values(env: dict[str, str]) -> None:
    with pytest.raises(ConfigError) as excinfo:
        Settings.from_env(env, load_env_file=False)
    assert excinfo.value.code == "invalid_configuration"


# ---------------------------------------------------------------------------
# GeminiProvider adapter with a fake chat model
# ---------------------------------------------------------------------------


def test_gemini_requires_non_empty_key() -> None:
    for key in ("", "   "):
        with pytest.raises(ProviderConfigurationError) as excinfo:
            GeminiProvider(api_key=key)
        assert excinfo.value.code == "provider_not_configured"


def test_gemini_success_path_sends_two_messages_and_extracts_text() -> None:
    payload = json.dumps({"status": "answered", "answer": "Claim [S1].", "evidence_ids": ["S1"]})
    model = FakeChatModel([FakeResponse(payload)])
    provider = _gemini(model)
    result = provider.generate("SYSTEM RULES", "USER DATA")
    assert result == payload
    assert len(model.calls) == 1
    system_msg, human_msg = model.calls[0]
    assert system_msg.content == "SYSTEM RULES"
    assert human_msg.content == "USER DATA"
    assert type(system_msg).__name__ == "SystemMessage"
    assert type(human_msg).__name__ == "HumanMessage"


def test_gemini_extracts_text_from_structured_content_parts() -> None:
    model = FakeChatModel([FakeResponse([{"type": "text", "text": '{"a": '}, "1}"])])
    provider = _gemini(model)
    assert provider.generate("s", "u") == '{"a": 1}'


def test_gemini_unexpected_response_content_type_is_an_error() -> None:
    model = FakeChatModel([FakeResponse(12345)])
    provider = _gemini(model)
    with pytest.raises(ProviderError) as excinfo:
        provider.generate("s", "u")
    assert excinfo.value.code == "provider_error"
    assert excinfo.value.retryable is False


def test_transient_429_is_retried_with_exponential_backoff() -> None:
    sleeps: list[float] = []
    model = FakeChatModel(
        [FakeHttpError("429 Too Many Requests", status_code=429), FakeHttpError("429 Too Many Requests", status_code=429), FakeResponse("ok")]
    )
    provider = _gemini(model, max_retries=2, backoff_seconds=1.5, sleep_fn=sleeps.append)
    assert provider.generate("s", "u") == "ok"
    assert len(model.calls) == 3
    assert sleeps == [1.5, 3.0]


def test_retries_are_bounded_and_raise_last_classified_error() -> None:
    sleeps: list[float] = []
    model = FakeChatModel([FakeHttpError("503 Service Unavailable", status_code=503)])
    provider = _gemini(model, max_retries=2, backoff_seconds=0.5, sleep_fn=sleeps.append)
    with pytest.raises(ProviderError) as excinfo:
        provider.generate("s", "u")
    assert excinfo.value.code == "provider_unavailable"
    assert excinfo.value.retryable is True
    assert excinfo.value.status_code == 503
    assert len(model.calls) == 3  # 1 initial + 2 retries
    assert sleeps == [0.5, 1.0]


def test_zero_retries_means_single_attempt() -> None:
    model = FakeChatModel([FakeHttpError("429", status_code=429)])
    sleeps: list[float] = []
    provider = _gemini(model, max_retries=0, sleep_fn=sleeps.append)
    with pytest.raises(ProviderError) as excinfo:
        provider.generate("s", "u")
    assert excinfo.value.code == "provider_rate_limited"
    assert len(model.calls) == 1 and sleeps == []


@pytest.mark.parametrize(
    ("exc", "expected_code"),
    [
        (FakeHttpError("API key not valid", status_code=401), "provider_auth_error"),
        (FakeHttpError("Forbidden: permission denied", status_code=403), "provider_auth_error"),
        (RuntimeError("PermissionDenied: caller lacks access"), "provider_auth_error"),
        (FakeHttpError("Service Unavailable", status_code=503), "provider_unavailable"),
        (RuntimeError("Internal error occurred"), "provider_unavailable"),
        (RuntimeError("Connection error while contacting upstream"), "provider_unavailable"),
        (TimeoutError("deadline exceeded"), "provider_timeout"),
        (RuntimeError("request timed out after 30s"), "provider_timeout"),
        (FakeHttpError("Resource exhausted: quota", status_code=429), "provider_rate_limited"),
        (RuntimeError("rate limit reached"), "provider_rate_limited"),
        (ValueError("some unexpected provider fault"), "provider_error"),
    ],
)
def test_exception_classification(exc: BaseException, expected_code: str) -> None:
    error = classify_provider_exception(exc)
    assert error.code == expected_code
    assert error.retryable == (expected_code in ("provider_rate_limited", "provider_timeout", "provider_unavailable"))
    # Raw exception text is never copied into the user-safe message.
    assert str(exc) not in error.message
    assert "some unexpected provider fault" not in error.message


def test_authentication_errors_are_not_retried() -> None:
    model = FakeChatModel([FakeHttpError("API key not valid", status_code=401), FakeResponse("should not be used")])
    sleeps: list[float] = []
    provider = _gemini(model, max_retries=3, sleep_fn=sleeps.append)
    with pytest.raises(ProviderError) as excinfo:
        provider.generate("s", "u")
    assert excinfo.value.code == "provider_auth_error"
    assert len(model.calls) == 1 and sleeps == []


def test_secret_material_never_appears_in_error_messages() -> None:
    secret = "AIzaSy-LEAKY-SECRET-ABCDEF123456"
    model = FakeChatModel([FakeHttpError(f"400 Bad Request for key {secret}", status_code=400)])
    provider = _gemini(model, max_retries=1, backoff_seconds=0)
    with pytest.raises(ProviderError) as excinfo:
        provider.generate("s", "u")
    assert secret not in excinfo.value.message
    assert secret not in str(excinfo.value)
    assert "400 Bad Request" not in excinfo.value.message


def test_provider_error_passthrough_in_classifier() -> None:
    original = ProviderError("safe message", code="provider_timeout", retryable=True)
    assert classify_provider_exception(original) is original
