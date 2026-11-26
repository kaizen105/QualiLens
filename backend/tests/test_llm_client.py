from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest
from groq import APIConnectionError, APIStatusError, AuthenticationError, RateLimitError

from app.services import llm_client
from app.services.llm_client import (
    LLMCallError,
    LLMConfigurationError,
    LLMRateLimitError,
    LLMResult,
    LLMUnavailableError,
    call_llm_with_telemetry,
)


def _mock_groq_response(content: str, prompt_tokens: int = 12, completion_tokens: int = 8):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        usage=SimpleNamespace(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
        ),
    )


def test_call_llm_primary_success_captures_telemetry_MOCKED(monkeypatch):
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _mock_groq_response('{"ok": true}', 20, 10)
    monkeypatch.setattr(llm_client, "client", mock_client)

    result = call_llm_with_telemetry("extract this")

    assert isinstance(result, LLMResult)
    assert result.content == '{"ok": true}'
    assert result.model == "llama-3.1-8b-instant"
    assert result.fallback_used is False
    assert result.latency_ms >= 0.0
    assert result.prompt_tokens == 20
    assert result.completion_tokens == 10
    assert result.total_tokens == 30


def test_call_llm_falls_back_on_rate_limit_MOCKED(monkeypatch):
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    resp = httpx.Response(429, request=req)
    rate_err = RateLimitError("rate limited", response=resp, body=None)

    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = [
        rate_err,
        _mock_groq_response('{"fallback": true}'),
    ]
    monkeypatch.setattr(llm_client, "client", mock_client)

    result = call_llm_with_telemetry("extract this")

    assert result.content == '{"fallback": true}'
    assert result.model == "llama-3.3-70b-versatile"
    assert result.fallback_used is True
    assert mock_client.chat.completions.create.call_count == 2
    first_call_model = mock_client.chat.completions.create.call_args_list[0].kwargs["model"]
    second_call_model = mock_client.chat.completions.create.call_args_list[1].kwargs["model"]
    assert first_call_model == "llama-3.1-8b-instant"
    assert second_call_model == "llama-3.3-70b-versatile"


def test_call_llm_falls_back_on_connection_error_MOCKED(monkeypatch):
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    conn_err = APIConnectionError(request=req)

    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = [
        conn_err,
        _mock_groq_response("ok from fallback"),
    ]
    monkeypatch.setattr(llm_client, "client", mock_client)

    result = call_llm_with_telemetry("hello")

    assert result.content == "ok from fallback"
    assert result.fallback_used is True
    assert result.model == "llama-3.3-70b-versatile"


def test_call_llm_raises_typed_error_when_both_fail_MOCKED(monkeypatch):
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    conn_err = APIConnectionError(request=req)

    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = [conn_err, conn_err]
    monkeypatch.setattr(llm_client, "client", mock_client)

    with pytest.raises(LLMUnavailableError):
        call_llm_with_telemetry("hello")

    assert mock_client.chat.completions.create.call_count == 2


def test_call_llm_raises_rate_limit_when_both_rate_limited_MOCKED(monkeypatch):
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    resp = httpx.Response(429, request=req)
    rate_err = RateLimitError("rate limited", response=resp, body=None)

    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = [rate_err, rate_err]
    monkeypatch.setattr(llm_client, "client", mock_client)

    with pytest.raises(LLMRateLimitError):
        call_llm_with_telemetry("hello")


def test_call_llm_no_fallback_on_auth_error_MOCKED(monkeypatch):
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    resp = httpx.Response(401, request=req)
    auth_err = AuthenticationError("invalid key", response=resp, body=None)

    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = auth_err
    monkeypatch.setattr(llm_client, "client", mock_client)

    with pytest.raises(LLMConfigurationError):
        call_llm_with_telemetry("hello")

    assert mock_client.chat.completions.create.call_count == 1


def test_call_llm_missing_client_raises_configuration_error_MOCKED(monkeypatch):
    monkeypatch.setattr(llm_client, "client", None)

    with pytest.raises(LLMConfigurationError):
        call_llm_with_telemetry("hello")


def test_call_llm_env_configurable_models_MOCKED(monkeypatch):
    monkeypatch.setenv("GROQ_PRIMARY_MODEL", "custom-primary-model")
    monkeypatch.setenv("GROQ_FALLBACK_MODEL", "custom-fallback-model")

    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = [
        APIConnectionError(request=req),
        _mock_groq_response("ok"),
    ]
    monkeypatch.setattr(llm_client, "client", mock_client)

    result = call_llm_with_telemetry("hello")

    assert result.model == "custom-fallback-model"
    assert mock_client.chat.completions.create.call_args_list[0].kwargs["model"] == "custom-primary-model"
    assert mock_client.chat.completions.create.call_args_list[1].kwargs["model"] == "custom-fallback-model"


def test_call_llm_json_mode_unsupported_400_retries_without_response_format_MOCKED(monkeypatch):
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    resp = httpx.Response(400, request=req)
    unsupported_err = APIStatusError(
        "response_format json_object is not supported for this model",
        response=resp,
        body={"error": {"message": "response_format json_object is not supported"}},
    )

    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = [
        unsupported_err,
        _mock_groq_response('{"input_type": "new"}', prompt_tokens=15, completion_tokens=5),
    ]
    monkeypatch.setattr(llm_client, "client", mock_client)

    result = call_llm_with_telemetry(
        "classify",
        system_prompt="You are a router.",
        json_mode=True,
    )

    assert result.content == '{"input_type": "new"}'
    assert result.fallback_used is False
    assert result.total_tokens == 20
    assert mock_client.chat.completions.create.call_count == 2
    first_kwargs = mock_client.chat.completions.create.call_args_list[0].kwargs
    second_kwargs = mock_client.chat.completions.create.call_args_list[1].kwargs
    assert first_kwargs["response_format"] == {"type": "json_object"}
    assert "response_format" not in second_kwargs
    assert second_kwargs["messages"][0]["role"] == "system"


def test_call_llm_arbitrary_400_does_not_fallback_from_json_mode_MOCKED(monkeypatch):
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    resp = httpx.Response(400, request=req)
    bad_req_err = APIStatusError(
        "context length exceeded",
        response=resp,
        body={"error": {"message": "context length exceeded"}},
    )

    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = bad_req_err
    monkeypatch.setattr(llm_client, "client", mock_client)

    with pytest.raises(LLMCallError, match="HTTP 400"):
        call_llm_with_telemetry("too long", json_mode=True)

    assert mock_client.chat.completions.create.call_count == 1
