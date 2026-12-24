import os
from dotenv import load_dotenv
from azure.storage.blob import BlobServiceClient

load_dotenv()


def _require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


DATABASE_URL: str = _require_env("DATABASE_URL")
SECRET_KEY: str = _require_env("SECRET_KEY")
ALGORITHM: str = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

CONNECTION_STRING = _require_env(
    "AZURE_STORAGE_CONNECTION_STRING"
)

CONTAINER_NAME = _require_env(
    "AZURE_CONTAINER_NAME"
)

MAX_FILE_SIZE = 10 * 1024 * 1024

blob_service = BlobServiceClient.from_connection_string(
    CONNECTION_STRING
)

container_client = blob_service.get_container_client(
    CONTAINER_NAME
)
