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


def test_rewrite_cache_reuses_same_relevant_context(monkeypatch):
    values = {}
    calls = []

    class MemoryCache:
        def get(self, namespace, key):
            return values.get((namespace, key))

        def set(self, namespace, key, value):
            values[(namespace, key)] = value

    class FakeGoogleChat:
        def __init__(self, **kwargs):
            pass

        def invoke(self, messages):
            calls.append(messages[0].content)
            return AIMessage(content="Give two supervised learning examples")

    monkeypatch.setattr(nodes, "ChatGoogleGenerativeAI", FakeGoogleChat)
    monkeypatch.setattr(nodes, "retrieval_cache", MemoryCache())

    def state(older_question, topic):
        return {
            "course_id": 1,
            "subtopic_id": None,
            "messages": [
                HumanMessage(content=older_question),
                AIMessage(content="Older answer"),
                HumanMessage(content=f"Explain {topic}"),
                AIMessage(content=f"{topic} uses labeled data."),
                HumanMessage(content="Give 2 examples of that"),
            ],
        }

    assert nodes.contextualize_query(state("Explain neural networks", "supervised learning"))
    assert nodes.contextualize_query(state("Explain clustering", "supervised learning"))
    assert len(calls) == 1
    assert "neural networks" not in calls[0]
    assert nodes.contextualize_query(state("Explain clustering", "reinforcement learning"))
    assert len(calls) == 2


def test_rewrite_history_keeps_older_turns_for_explicit_reference():
    messages = [
        HumanMessage(content="Explain neural networks"),
        AIMessage(content="Neural networks use layers."),
        HumanMessage(content="Explain supervised learning"),
        AIMessage(content="Supervised learning uses labels."),
        HumanMessage(content="Compare that with the previous topic"),
    ]
    history = nodes.rewrite_history(messages, "Compare that with the previous topic")
    assert "Explain neural networks" in history
