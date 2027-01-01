from medha.config import settings
from medha.database import redis_cache
from medha.security.tokens import create_access_token, verify_access_token


def test_cache_uses_azure_redis_settings_and_scoped_keys(monkeypatch):
    connection = {}
    values = {}
    expiries = {}

    class FakeRedis:
        def __init__(self, **kwargs):
            connection.update(kwargs)

        def get(self, key):
            return values.get(key)

        def set(self, key, value, **kwargs):
            expiries[key] = kwargs.get("ex")
            values[key] = value

    monkeypatch.setattr(settings, "REDIS_CACHE_PREFIX", "rag-test")
    monkeypatch.setattr(settings, "REDIS_HOSTNAME", "medha.redis.azure.net")
    monkeypatch.setattr(settings, "REDIS_ACCESS_KEY", "test-key")
    monkeypatch.setattr(settings, "REDIS_SSL", "true")
    monkeypatch.setattr(settings, "TLS_PORT", "10000")
    monkeypatch.setattr(redis_cache, "Redis", FakeRedis)

    cache = redis_cache.RedisCache()
    cache.set("test", "key", {"value": 1})
    cache.set("test", "short", {"value": 2}, ttl_seconds=300)

    assert connection["host"] == "medha.redis.azure.net"
    assert connection["port"] == 10000
    assert connection["password"] == "test-key"
    assert connection["ssl"] is True
    assert cache.scope == "rag-test"
    assert cache.get("test", "key") == {"value": 1}
    assert expiries[cache._generate_key("test", "key")] == 24 * 60 * 60
    assert expiries[cache._generate_key("test", "short")] == 300
    assert redis_cache.RedisCache(scope="repository").get("test", "key") is None


def test_tokens_use_settings_secret(monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "test-secret-key-with-at-least-32-bytes")
    token = create_access_token(42)
    assert verify_access_token(token)["sub"] == "42"
