import logging

import pybreaker

from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

from .llm_service import get_llm


logger = logging.getLogger(__name__)

# Open after 5 consecutive failures.
# Allow a recovery attempt after 30 seconds.
llm_breaker = pybreaker.CircuitBreaker(
    fail_max=5,
    reset_timeout=30
)


@llm_breaker
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(
        multiplier=1,
        min=1,
        max=4
    ),
    retry=retry_if_exception_type(
        (TimeoutError, ConnectionError)
    ),
    reraise=True
)
def invoke_llm(messages, output_schema):
    """
    Invoke Gemini with retry and circuit-breaker protection.
    """

    llm = get_llm().with_structured_output(
        output_schema
    )

    logger.info("Calling Gemini LLM")

    return llm.invoke(messages)