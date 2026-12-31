from langchain_core.messages import AIMessage, HumanMessage

from medha.config import settings
from medha.workflow.rag_workflow import nodes


def test_follow_up_query_uses_google_chat_model(monkeypatch):
    calls = []

    class NoCache:
        def get(self, *args):
            return None

        def set(self, *args):
            pass

    class FakeGoogleChat:
        def __init__(self, **kwargs):
            calls.append(kwargs)

        def invoke(self, messages):
            assert "Latest question: How does it learn?" in messages[0].content
            return AIMessage(content="How does machine learning learn from data?")

    monkeypatch.setattr(nodes, "ChatGoogleGenerativeAI", FakeGoogleChat)
    monkeypatch.setattr(nodes, "retrieval_cache", NoCache())

    first_turn = {"messages": [HumanMessage(content="What is machine learning?")]}
    assert nodes.contextualize_query(first_turn) == "What is machine learning?"
    assert calls == []

    follow_up = {
        "course_id": 1,
        "subtopic_id": None,
        "messages": [
            HumanMessage(content="What is machine learning?"),
            AIMessage(content="It learns patterns from data."),
            HumanMessage(content="How does it learn?"),
        ]
    }
    assert nodes.contextualize_query(follow_up) == "How does machine learning learn from data?"
    assert calls == [{
        "model": settings.GOOGLE_CHAT_MODEL,
        "google_api_key": settings.GOOGLE_API_KEY,
        "max_tokens": 128,
        "max_retries": 0,
    }]
