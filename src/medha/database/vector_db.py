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

def validate_embedding_dimensions() -> int:     
    # Actual API output is the source of truth, not a hardcoded value.     
    actual = len(get_embeddings().embed_query("dimension check"))     
    description = get_pinecone_client().describe_index(PINECONE_INDEX_NAME)     
    configured = int(description.dimension)     
    if actual != configured:         
        raise RuntimeError(            
        f"Gemini output={actual}, Pinecone index={configured}. "             
        "Create/select an index with matching dimensions."         
        )
    return actual 