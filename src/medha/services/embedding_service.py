from langchain_core.embeddings import Embeddings
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from medha.config import settings
from medha.database.redis_cache import RedisCache   


class CustomEmbeddings(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError("Custom embedding model is not implemented yet.")

    def embed_query(self, text: str) -> list[float]:
        raise NotImplementedError("Custom embedding model is not implemented yet.")


class CachedEmbeddings(Embeddings):
    def __init__(self, model: Embeddings, model_name: str):
        self.model = model
        self.model_name = model_name
        self.cache = RedisCache()
        
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        # Document embeddings are not cached.
        return self.model.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        namespace = f"query_embedding:{self.model_name}"

        cached = self.cache.get(namespace, text)

        if cached is not None:
            print("Redis query embedding cache HIT")
            return cached

        print("Redis query embedding cache MISS")

        embedding = self.model.embed_query(text)

        self.cache.set(namespace, text, embedding)

        return embedding


def get_embedding_model() -> Embeddings:
    provider = settings.EMBEDDING_PROVIDER.lower()

    if provider == "google":
        if not settings.GOOGLE_API_KEY:
            raise RuntimeError(
                "GOOGLE_API_KEY is required when EMBEDDING_PROVIDER=google"
            )

        model = GoogleGenerativeAIEmbeddings(
            model=settings.GOOGLE_EMBEDDING_MODEL,
            google_api_key=settings.GOOGLE_API_KEY,
        )

        return CachedEmbeddings(
            model=model,
            model_name=f"google:{settings.GOOGLE_EMBEDDING_MODEL}"
        )

    if provider == "custom":
        return CustomEmbeddings()

    raise ValueError(
        f"Unsupported EMBEDDING_PROVIDER: {settings.EMBEDDING_PROVIDER}"
    )