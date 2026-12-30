from medha.config import settings
from medha.database.disk_cache import DiskCache
from medha.security.tokens import create_access_token, verify_access_token


def test_cache_uses_configured_path(tmp_path, monkeypatch):
    cache_path = tmp_path / "cache" / "rag.db"
    monkeypatch.setattr(settings, "RAG_CACHE_DB_PATH", cache_path)

    cache = DiskCache()
    cache.set("test", "key", {"value": 1})

    assert cache_path.exists()
    assert cache.get("test", "key") == {"value": 1}


def test_tokens_use_settings_secret(monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "test-secret-key-with-at-least-32-bytes")
    token = create_access_token(42)
    assert verify_access_token(token)["sub"] == "42"
