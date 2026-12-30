"""Application configuration. Read environment variables only in this module."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


# Database and authentication
DATABASE_URL: str = _required("DATABASE_URL")
SECRET_KEY: str = _required("SECRET_KEY")
ALGORITHM: str = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

# Chat and embeddings
GOOGLE_API_KEY: str | None = os.getenv("GOOGLE_API_KEY")
GOOGLE_CHAT_MODEL: str = os.getenv("GOOGLE_CHAT_MODEL", "gemini-3.5-flash-lite")
GOOGLE_EMBEDDING_MODEL: str = os.getenv("GOOGLE_EMBEDDING_MODEL", "models/gemini-embedding-001")
GROQ_API_KEY: str | None = os.getenv("GROQ_API_KEY")
GROQ_CHAT_MODEL: str = os.getenv("GROQ_CHAT_MODEL", "openai/gpt-oss-20b")
EMBEDDING_PROVIDER: str = os.getenv("EMBEDDING_PROVIDER", "google")

# Documents and local persistence
UPLOAD_DIR: Path = Path(os.getenv("UPLOAD_DIR", "uploads"))
MAX_FILE_SIZE: int = 10 * 1024 * 1024
CHUNK_SIZE: int = int(os.getenv("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP: int = int(os.getenv("CHUNK_OVERLAP", "200"))
CHROMA_PERSIST_DIR: Path = Path(os.getenv("CHROMA_PERSIST_DIR", "chroma_db"))
RAG_CACHE_DB_PATH: Path = Path(os.getenv("RAG_CACHE_DB_PATH", "rag_cache.db"))
CHAT_CHECKPOINT_DB_PATH: Path = Path(os.getenv("CHAT_CHECKPOINT_DB_PATH", "chat_checkpoints.db"))
AGENTIC_CHECKPOINT_DB_PATH: Path = Path(os.getenv("AGENTIC_CHECKPOINT_DB_PATH", "medha_checkpoints.db"))

# MCP server authentication
MEDHA_MCP_ACCESS_TOKEN: str | None = os.getenv("MEDHA_MCP_ACCESS_TOKEN")
MEDHA_MCP_ISSUER_URL: str | None = os.getenv("MEDHA_MCP_ISSUER_URL")
MEDHA_MCP_RESOURCE_URL: str | None = os.getenv("MEDHA_MCP_RESOURCE_URL")
MEDHA_MCP_JWKS_URL: str | None = os.getenv("MEDHA_MCP_JWKS_URL")
MEDHA_MCP_USER_ID_CLAIM: str = os.getenv("MEDHA_MCP_USER_ID_CLAIM", "medha_user_id")

# Optional environment values reserved for integrations outside the current app.
ADMIN_PASSWORD: str | None = os.getenv("ADMIN_PASSWORD")
AZURE_CONTAINER_NAME: str | None = os.getenv("AZURE_CONTAINER_NAME")
AZURE_STORAGE_CONNECTION_STRING: str | None = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
PINECONE_API_KEY: str | None = os.getenv("PINECONE_API_KEY")
PINECONE_INDEX_NAME: str | None = os.getenv("PINECONE_INDEX_NAME")
REDIS_ACCESS_KEY: str | None = os.getenv("REDIS_ACCESS_KEY")
REDIS_HOSTNAME: str | None = os.getenv("REDIS_HOSTNAME")
REDIS_SSL: str | None = os.getenv("REDIS_SSL")
TLS_PORT: str | None = os.getenv("TLS_PORT")
