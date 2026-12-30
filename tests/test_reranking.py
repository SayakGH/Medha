from langchain_core.documents import Document
from langchain_core.messages import AIMessage, HumanMessage

from medha.config import settings
from medha.workflow.rag_workflow import nodes, reranking


def test_google_reranks_documents_and_invalid_output_falls_back(monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_API_KEY", "test-key")
    docs = [
        Document(page_content="General background", id="a"),
        Document(page_content="Direct answer", id="b"),
        Document(page_content="Related example", id="c"),
    ]
    replies = iter([
        [{"type": "text", "text": '{"ranked_ids": [2, 3, 1]}'}],
        '{"ranked_ids": [3, 2, 1]}',
        '{"ranked_ids": [2, 2, 1]}',
    ])

    class FakeGoogleChat:
        def __init__(self, **kwargs):
            assert kwargs["model"] == settings.GOOGLE_CHAT_MODEL
            assert kwargs["response_mime_type"] == "application/json"

        def invoke(self, messages):
            assert "Direct answer" in messages[0].content
            return AIMessage(content=next(replies))

    monkeypatch.setattr(reranking, "ChatGoogleGenerativeAI", FakeGoogleChat)

    assert [doc.id for doc in reranking.rerank_documents("What is the answer?", docs, k=2)] == ["b", "c"]
    assert [doc.id for doc in reranking.rerank_documents("What is the answer?", docs, k=2)] == ["c", "b"]
    assert [doc.id for doc in reranking.rerank_documents("What is the answer?", docs, k=2)] == ["a", "b"]


def test_retrieve_node_uses_reranked_passages(monkeypatch):
    class NoCache:
        def get(self, *args):
            return None

        def set(self, *args):
            pass

    docs = [
        Document(page_content="First passage", id="a", metadata={"document_id": 1, "subtopic_id": 2, "filename": "first.pdf"}),
        Document(page_content="Better passage", id="b", metadata={"document_id": 2, "subtopic_id": 2, "filename": "better.pdf"}),
    ]
    calls = []
    monkeypatch.setattr(nodes, "retrieval_cache", NoCache())
    monkeypatch.setattr(nodes, "get_vector_store", lambda: object())

    def fake_hybrid(store, query, scope, k):
        calls.append(("hybrid", query, scope, k))
        return docs

    def fake_rerank(query, candidates, k):
        calls.append(("rerank", query, candidates, k))
        return [docs[1], docs[0]]

    monkeypatch.setattr(nodes, "hybrid_search", fake_hybrid)
    monkeypatch.setattr(nodes, "rerank_documents", fake_rerank)

    result = nodes.retrieve_node({
        "course_id": 1,
        "subtopic_id": 2,
        "messages": [HumanMessage(content="Explain this")],
    })

    assert calls[0] == ("hybrid", "Explain this", {"$and": [{"course_id": 1}, {"subtopic_id": 2}]}, 12)
    assert calls[1] == ("rerank", "Explain this", docs, 4)
    assert result["context"].startswith("[Source: better.pdf]\nBetter passage")
    assert result["sources"][0]["filename"] == "better.pdf"
