import os
from dotenv import load_dotenv
from azure.storage.blob import BlobServiceClient

load_dotenv()


def _require_env(name: str) -> str:
    value = os.getenv(name)

    if not value:
        raise RuntimeError(
            f"Missing required environment variable: {name}"
        )

    return value

DATABASE_URL: str = _require_env("DATABASE_URL")

SECRET_KEY: str = _require_env("SECRET_KEY")

ALGORITHM: str = os.getenv("ALGORITHM", "HS256")

ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15")
)

REFRESH_TOKEN_EXPIRE_DAYS: int = int(
    os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7")
)


CONNECTION_STRING: str = _require_env(
    "AZURE_STORAGE_CONNECTION_STRING"
)

CONTAINER_NAME: str = _require_env(
    "AZURE_CONTAINER_NAME"
)

MAX_FILE_SIZE: int = 10 * 1024 * 1024  # 10 MB


BLOB_SERVICE = BlobServiceClient.from_connection_string(
    CONNECTION_STRING
)

CONTAINER_CLIENT = BLOB_SERVICE.get_container_client(
    CONTAINER_NAME
)


REDIS_HOSTNAME: str = _require_env(
    "REDIS_HOSTNAME"
)

TLS_PORT: int = int(
    os.getenv("TLS_PORT", "10000")
)

REDIS_ACCESS_KEY: str = _require_env(
    "REDIS_ACCESS_KEY"
)

REDIS_SSL: bool = os.getenv(
    "REDIS_SSL", "True"
).strip().lower() in ("true", "1", "yes")

PINECONE_API_KEY: str = _require_env(
    "PINECONE_API_KEY"
)

PINECONE_INDEX_NAME: str = _require_env(
    "PINECONE_INDEX_NAME"
)

GOOGLE_API_KEY: str = _require_env(
    "GOOGLE_API_KEY"
)

GOOGLE_EMBEDDING_MODEL: str = os.getenv(
    "GOOGLE_EMBEDDING_MODEL",
    "models/gemini-embedding-001"
)