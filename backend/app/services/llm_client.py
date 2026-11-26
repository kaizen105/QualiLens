import logging
import os
import time
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv
from groq import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    Groq,
    RateLimitError,
)

load_dotenv()

logger = logging.getLogger(__name__)


# Custom Exceptions for LLM errors
class LLMCallError(Exception):
    """Base exception raised when communicating with the LLM provider fails."""
    pass


class LLMConfigurationError(LLMCallError):
    """Raised when the LLM client is uninitialized or credentials are invalid."""
    pass


class LLMRateLimitError(LLMCallError):
    """Raised when the LLM provider rejects a request due to rate limiting (HTTP 429)."""
    pass


class LLMUnavailableError(LLMCallError):
    """Raised when the LLM provider is unreachable, times out, or returns 5xx."""
    pass


class LLMResponseError(LLMCallError):
    """Raised when the LLM provider returns an empty or malformed response object."""
    pass


@dataclass
class LLMResult:
    """Structured result from an LLM invocation including telemetry."""
    content: str
    model: str
    fallback_used: bool
    latency_ms: float
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None


# Initialize the Groq client
# It automatically reads the GROQ_API_KEY environment variable if not passed explicitly.
try:
    _api_key = os.getenv("GROQ_API_KEY")
    client = Groq(api_key=_api_key) if _api_key else None
except Exception as e:
    logger.warning("Groq client failed to initialize: %s", e)
    client = None


def _get_default_primary_model() -> str:
    return os.getenv("GROQ_PRIMARY_MODEL", "llama-3.1-8b-instant")


def _get_default_fallback_model() -> str:
    return os.getenv("GROQ_FALLBACK_MODEL", "llama-3.3-70b-versatile")


def _get_default_timeout() -> float:
    try:
        return float(os.getenv("GROQ_TIMEOUT_SECONDS", "30.0"))
    except ValueError:
        return 30.0


def _map_groq_exception(exc: Exception) -> tuple[LLMCallError, bool]:
    """Maps Groq SDK exceptions to typed LLMCallError subclasses and retryability."""
    if isinstance(exc, LLMCallError):
        retryable = isinstance(exc, (LLMRateLimitError, LLMUnavailableError, LLMResponseError))
        return exc, retryable
    if isinstance(exc, AuthenticationError):
        return LLMConfigurationError("LLM provider authentication failed."), False
    if isinstance(exc, RateLimitError):
        return LLMRateLimitError("LLM provider rate limit exceeded."), True
    if isinstance(exc, (APIConnectionError, APITimeoutError)):
        return LLMUnavailableError("LLM provider is unreachable or timed out."), True
    if isinstance(exc, APIStatusError):
        status = getattr(exc, "status_code", 500)
        if status == 429:
            return LLMRateLimitError("LLM provider rate limit exceeded."), True
        if status >= 500:
            return LLMUnavailableError(f"LLM provider server error (HTTP {status})."), True
        return LLMCallError(f"LLM provider rejected request (HTTP {status})."), False
    return LLMUnavailableError(f"Failed to communicate with LLM provider: {type(exc).__name__}"), True


def _invoke_single_model(prompt: str, model_name: str, timeout: float) -> LLMResult:
    start = time.perf_counter()
    response = client.chat.completions.create(
        messages=[{"role": "user", "content": prompt}],
        model=model_name,
        temperature=0.0,
        timeout=timeout,
    )
    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)

    choices = getattr(response, "choices", None)
    if not choices:
        raise LLMResponseError("LLM provider returned no completion choices.")
    content = getattr(choices[0].message, "content", None)
    if content is None:
        raise LLMResponseError("LLM provider returned empty message content.")

    usage = getattr(response, "usage", None)
    prompt_tokens = getattr(usage, "prompt_tokens", None) if usage is not None else None
    completion_tokens = getattr(usage, "completion_tokens", None) if usage is not None else None
    total_tokens = getattr(usage, "total_tokens", None) if usage is not None else None

    return LLMResult(
        content=content,
        model=model_name,
        fallback_used=False,
        latency_ms=latency_ms,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
    )


def call_llm_with_telemetry(
    prompt: str,
    model: Optional[str] = None,
    fallback_model: Optional[str] = None,
    timeout: Optional[float] = None,
) -> LLMResult:
    """
    Calls the Groq API with primary/fallback retry logic and captures latency/token telemetry.
    """
    if not client:
        raise LLMConfigurationError("Groq client is not initialized. Check your GROQ_API_KEY.")

    primary = model or _get_default_primary_model()
    fallback = _get_default_fallback_model() if fallback_model is None else fallback_model
    effective_timeout = _get_default_timeout() if timeout is None else timeout

    try:
        return _invoke_single_model(prompt, primary, effective_timeout)
    except Exception as primary_exc:
        mapped_err, retryable = _map_groq_exception(primary_exc)
        if not retryable or not fallback or fallback == primary:
            raise mapped_err from primary_exc

        logger.warning(
            "Primary model '%s' failed (%s); retrying with fallback model '%s'.",
            primary,
            type(mapped_err).__name__,
            fallback,
        )
        try:
            result = _invoke_single_model(prompt, fallback, effective_timeout)
            result.fallback_used = True
            return result
        except Exception as fallback_exc:
            mapped_fallback_err, _ = _map_groq_exception(fallback_exc)
            raise mapped_fallback_err from fallback_exc


def call_llm(
    prompt: str,
    model: Optional[str] = None,
    fallback_model: Optional[str] = None,
) -> str:
    """
    Backward-compatible wrapper returning only the text content from call_llm_with_telemetry.
    """
    return call_llm_with_telemetry(prompt, model=model, fallback_model=fallback_model).content
