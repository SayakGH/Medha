import json
import math
import sqlite3
import time
from pathlib import Path

from medha.database.disk_cache import DiskCache


class SemanticCache:
    def __init__(self, db_path: str | Path | None = None, threshold=0.95):
        self.cache = DiskCache(db_path)
        self.db_path = self.cache.db_path
        self.threshold = threshold

        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS semantic_cache (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    namespace TEXT NOT NULL,
                    query TEXT NOT NULL,
                    embedding TEXT NOT NULL,
                    value TEXT NOT NULL,
                    timestamp REAL NOT NULL
                )
            """)

    def cosine_similarity(self, a, b):
        if len(a) != len(b) or not a:
            return 0.0

        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(y * y for y in b))

        if norm_a == 0 or norm_b == 0:
            return 0.0

        return dot / (norm_a * norm_b)

    def get(self, namespace, embedding, ttl=86400):
        best_score = self.threshold
        best_value = None
        now = time.time()

        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT embedding, value, timestamp
                FROM semantic_cache
                WHERE namespace = ?
                """,
                (namespace,)
            ).fetchall()

        for stored_embedding, stored_value, timestamp in rows:
            if now - timestamp > ttl:
                continue

            similarity = self.cosine_similarity(
                embedding,
                json.loads(stored_embedding)
            )

            if similarity >= best_score:
                best_score = similarity
                best_value = json.loads(stored_value)

        return best_value

    def set(self, namespace, query, embedding, value):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO semantic_cache
                (namespace, query, embedding, value, timestamp)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    namespace,
                    query,
                    json.dumps(embedding),
                    json.dumps(value),
                    time.time()
                )
            )
