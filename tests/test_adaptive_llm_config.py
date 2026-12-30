import pytest

from medha.config import settings
from medha.services.agentic import llm_service


def test_adaptive_llm_uses_configured_google_model(monkeypatch):
    captured = {}

    def fake_chat(**kwargs):
        captured.update(kwargs)
        return object()

    monkeypatch.setattr(settings, "GOOGLE_API_KEY", "test-key")
    monkeypatch.setattr(settings, "GOOGLE_CHAT_MODEL", "test-google-model")
    monkeypatch.setattr(llm_service, "ChatGoogleGenerativeAI", fake_chat)

    llm_service.get_llm()

    assert captured["model"] == "test-google-model"
    assert captured["google_api_key"] == "test-key"
    assert "temperature" not in captured


def test_adaptive_llm_requires_google_key(monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_API_KEY", None)
    with pytest.raises(RuntimeError, match="GOOGLE_API_KEY"):
        llm_service.get_llm()
