import os
from pathlib import Path
from dotenv import load_dotenv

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
GROQ_API_KEY: str | None = os.getenv("GROQ_API_KEY")
GROQ_CHAT_MODEL: str = os.getenv("GROQ_CHAT_MODEL", "openai/gpt-oss-20b")
UPLOAD_DIR: Path = Path(os.getenv("UPLOAD_DIR", "uploads"))
MAX_FILE_SIZE = 10 * 1024 * 1024

GOOGLE_API_KEY: str | None = os.getenv("GOOGLE_API_KEY")
EMBEDDING_PROVIDER: str = os.getenv("EMBEDDING_PROVIDER", "google")
GOOGLE_EMBEDDING_MODEL: str = os.getenv("GOOGLE_EMBEDDING_MODEL", "models/gemini-embedding-001")
GOOGLE_CHAT_MODEL: str = os.getenv("GOOGLE_CHAT_MODEL", "gemini-3.5-flash-lite")
CHROMA_PERSIST_DIR: Path = Path(os.getenv("CHROMA_PERSIST_DIR", "chroma_db"))
CHAT_CHECKPOINT_DB_PATH: Path = Path(os.getenv("CHAT_CHECKPOINT_DB_PATH", "chat_checkpoints.db"))
CHUNK_SIZE: int = int(os.getenv("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP: int = int(os.getenv("CHUNK_OVERLAP", "200"))
