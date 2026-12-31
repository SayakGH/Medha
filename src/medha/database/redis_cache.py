import hashlib
import json

from medha.database.redis_client import get_redis_client


class RedisCache:
    def __init__(self):
        self.client = get_redis_client()

    def _generate_key(self, namespace: str, data: str) -> str:
        text = f"{namespace}:{data}"
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def get(self, namespace: str, data: str):
        key = self._generate_key(namespace, data)

        value = self.client.get(key)

        return json.loads(value) if value is not None else None

    def set(self, namespace: str, data: str, value, ttl: int = 86400):
        key = self._generate_key(namespace, data)

        self.client.set(
            key,
            json.dumps(value),
            ex=ttl,
        )