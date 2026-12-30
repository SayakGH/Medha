"""LLM retries, circuit breakers, and Gemini-to-Groq fallback for MEDHA."""

import logging
from functools import lru_cache

import httpx
import pybreaker
from google.api_core.exceptions import DeadlineExceeded, ServiceUnavailable
from langchain_core.messages import HumanMessage, AIMessage
from groq import APIConnectionError, APITimeoutError
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_fixed

from medha.config import settings

logger = logging.getLogger(__name__)


class LLMServiceUnavailable(Exception):
    """No configured provider could complete the request."""


@lru_cache(maxsize=1)
def get_chat_llms():
    providers = []
    if settings.GOOGLE_API_KEY:
        providers.append(ChatGoogleGenerativeAI(
            model=settings.GOOGLE_CHAT_MODEL,
            google_api_key=settings.GOOGLE_API_KEY,
            timeout=10,
            max_retries=0,
        ))
    if settings.GROQ_API_KEY:
        providers.append(ChatGroq(
            model=settings.GROQ_CHAT_MODEL,
            api_key=settings.GROQ_API_KEY,
            timeout=10,
            max_retries=0,
        ))
    if not providers:
        raise RuntimeError("Set GOOGLE_API_KEY or GROQ_API_KEY to enable chat.")
    return providers


def error_status(exc):
    status = getattr(exc, "status_code", None)
    if status is None:
        status = getattr(getattr(exc, "response", None), "status_code", None)
    if status is None:
        status = getattr(exc, "code", None)
    return status if isinstance(status, int) else None


def is_timeout(exc):
    return isinstance(exc, (
        TimeoutError, httpx.TimeoutException, APITimeoutError, DeadlineExceeded,
    ))


def is_retryable(exc):
    status = error_status(exc)
    if status is not None:
        return status in (500, 502, 503, 504)
    return isinstance(exc, (
        ConnectionError, httpx.NetworkError, APIConnectionError,
        ServiceUnavailable,
    )) and not is_timeout(exc)


def is_provider_failure(exc):
    status = error_status(exc)
    return (
        status == 429
        or is_retryable(exc)
        or is_timeout(exc)
    )


# The breaker counts only availability problems, not bad requests or bugs.
gemini_breaker = pybreaker.CircuitBreaker(
    fail_max=3, reset_timeout=30, name="gemini",
    exclude=[lambda exc: not is_provider_failure(exc)],
)
groq_breaker = pybreaker.CircuitBreaker(
    fail_max=3, reset_timeout=30, name="groq",
    exclude=[lambda exc: not is_provider_failure(exc)],
)


@retry(
    retry=retry_if_exception(is_retryable),
    stop=stop_after_attempt(2),
    wait=wait_fixed(0.5),
    reraise=True,
)
def invoke_with_retry(llm, messages):
    return llm.invoke(messages)

def normalize_messages(messages):
    normalized = []
 
    for msg in messages:
        if isinstance(msg, AIMessage):
            if isinstance(msg.content, str):
                text = msg.content
            else:
                text = "\n".join(
                    block["text"]
                    for block in msg.content
                    if isinstance(block, dict)
                    and block.get("type") == "text"
                    and isinstance(block.get("text"), str)
                )
 
            normalized.append(AIMessage(content=text))
 
        else:
            normalized.append(msg)
 
    return normalized


def invoke_llm(messages):
    """Try Gemini first, then Groq on provider errors or open circuits."""
    messages = normalize_messages(messages)
    breakers = {
        "ChatGoogleGenerativeAI": gemini_breaker,
        "ChatGroq": groq_breaker,
    }
    last_error = None

    for llm in get_chat_llms():
        name = type(llm).__name__
        try:
            return breakers[name].call(invoke_with_retry, llm, messages)
        except pybreaker.CircuitBreakerError as exc:
            last_error = exc
            logger.warning("LLM circuit open or tripped: %s; trying fallback", name)
        except Exception as exc:
            if not is_provider_failure(exc) and error_status(exc) not in (401, 403):
                raise  # Invalid input or programming error: don't mask it.
            last_error = exc
            logger.warning("LLM provider failed: %s (%s); trying fallback", name, type(exc).__name__)

    raise LLMServiceUnavailable("All configured LLM providers are unavailable.") from last_error
