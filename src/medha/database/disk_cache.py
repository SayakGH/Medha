import hashlib
import json
import sqlite3
from pathlib import Path

from medha.config import settings


class DiskCache:
    def __init__(self, db_path: str | Path | None = None):
        self.db_path = Path(db_path or settings.RAG_CACHE_DB_PATH)

        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS cache (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)

    def _generate_key(self, namespace: str, data: str) -> str:
        text = f"{namespace}:{data}"
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def get(self, namespace: str, data: str):
        key = self._generate_key(namespace, data)

        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT value FROM cache WHERE key = ?",
                (key,)
            ).fetchone()

        return json.loads(row[0]) if row else None

    def set(self, namespace: str, data: str, value):
        key = self._generate_key(namespace, data)

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO cache (key, value)
                VALUES (?, ?)
                """,
                (key, json.dumps(value))
            )
