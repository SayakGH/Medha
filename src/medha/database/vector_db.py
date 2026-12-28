from functools import lru_cache

from pinecone import Pinecone
from langchain_pinecone import PineconeVectorStore
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from medha.config import (
    PINECONE_API_KEY,
    PINECONE_INDEX_NAME,
    GOOGLE_API_KEY,
    GOOGLE_EMBEDDING_MODEL,
)


@lru_cache(maxsize=1)
def get_pinecone_client() -> Pinecone:
    """
    Initialize and cache the Pinecone client.
    """
    return Pinecone(
        api_key=PINECONE_API_KEY
    )


@lru_cache(maxsize=1)
def get_pinecone_index():
    """
    Get and cache the Pinecone index.
    """
    return get_pinecone_client().Index(
        PINECONE_INDEX_NAME
    )


@lru_cache(maxsize=1)
def get_embeddings() -> GoogleGenerativeAIEmbeddings:
    """
    Initialize and cache the Gemini embedding model.
    """
    return GoogleGenerativeAIEmbeddings(
        model=GOOGLE_EMBEDDING_MODEL,
        google_api_key=GOOGLE_API_KEY,
    )


@lru_cache(maxsize=1)
def get_vector_store() -> PineconeVectorStore:
    """
    Initialize and cache the Pinecone vector store.
    """
    return PineconeVectorStore(
        index=get_pinecone_index(),
        embedding=get_embeddings(),
    )