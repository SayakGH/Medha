import hashlib
import json

from redis import Redis

from medha.config import settings


class RedisCache:
    DEFAULT_TTL_SECONDS = 24 * 60 * 60

    def __init__(self, scope: str | None = None):
        """Store JSON cache values in the configured Azure Redis instance."""
        if not settings.REDIS_HOSTNAME or not settings.REDIS_ACCESS_KEY:
            raise RuntimeError("REDIS_HOSTNAME and REDIS_ACCESS_KEY are required for caching")
        self.client = Redis(
            host=settings.REDIS_HOSTNAME,
            port=int(settings.TLS_PORT or 10000),
            password=settings.REDIS_ACCESS_KEY,
            ssl=(settings.REDIS_SSL or "true").lower() in {"1", "true", "yes", "on"},
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
        )
        self.scope = scope or settings.REDIS_CACHE_PREFIX

    def _generate_key(self, namespace: str, data: str) -> str:
        text = f"{namespace}:{data}"
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        return f"medha:cache:{self.scope}:{digest}"

    def get(self, namespace: str, data: str):
        key = self._generate_key(namespace, data)

        value = self.client.get(key)
        return json.loads(value) if value is not None else None

    def set(self, namespace: str, data: str, value, ttl_seconds: int = DEFAULT_TTL_SECONDS):
        key = self._generate_key(namespace, data)

        self.client.set(key, json.dumps(value), ex=ttl_seconds)
