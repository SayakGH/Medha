from langchain_core.embeddings import Embeddings
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from medha.config import settings


class CustomEmbeddings(Embeddings):
    """Adapter for a custom embedding model (replace methods with your model inference)."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError(
            "Custom embedding model is not implemented yet. "
            "Implement embed_documents or set EMBEDDING_PROVIDER=google."
        )

    def embed_query(self, text: str) -> list[float]:
        raise NotImplementedError(
            "Custom embedding model is not implemented yet. "
            "Implement embed_query or set EMBEDDING_PROVIDER=google."
        )


def get_embedding_model() -> Embeddings:
    """Return the configured embedding model (Google by default, swappable to custom)."""
    provider = settings.EMBEDDING_PROVIDER.lower()
    if provider == "google":
        if not settings.GOOGLE_API_KEY:
            raise RuntimeError("GOOGLE_API_KEY is required when EMBEDDING_PROVIDER=google")
        return GoogleGenerativeAIEmbeddings(
            model=settings.GOOGLE_EMBEDDING_MODEL,
            google_api_key=settings.GOOGLE_API_KEY,
        )
    if provider == "custom":
        return CustomEmbeddings()
    raise ValueError(f"Unsupported EMBEDDING_PROVIDER: {settings.EMBEDDING_PROVIDER}")
