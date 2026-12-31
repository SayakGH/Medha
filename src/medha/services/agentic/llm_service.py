from langchain_google_genai import ChatGoogleGenerativeAI

from medha.config import settings


def get_llm():
    """
    Return the configured Gemini LLM client.
    """

    if not settings.GOOGLE_API_KEY:
        raise RuntimeError(
            "GOOGLE_API_KEY is missing from .env"
        )

    return ChatGoogleGenerativeAI(
        model=settings.GOOGLE_CHAT_MODEL,
        google_api_key=settings.GOOGLE_API_KEY,
        max_retries=0,
        timeout=20
    )
