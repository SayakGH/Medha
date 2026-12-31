from langchain_core.messages import AIMessage, HumanMessage

from medha.workflow.rag_workflow import nodes, tools


class NoCache:
    def get(self, *args):
        return None

    def set(self, *args):
        pass


def test_course_rag_chat_with_sqlite_persistence_and_access_control(
    client,
    admin_headers,
    learner_a_headers,
    learner_b_headers,
    draft_course,
    subtopic,
    sample_question_payload,
    monkeypatch,
):
    course_id = draft_course["id"]
    sub_id = subtopic["id"]

    upload = client.post(
        f"/subtopics/{sub_id}/documents",
        files={
            "file": (
                "transformers.txt",
                b"Attention Is All You Need introduced the Transformer architecture in 2017.",
                "text/plain",
            )
        },
        headers=admin_headers,
    )
    assert upload.status_code == 201
    document_id = upload.json()["id"]

    tool_queries = []

    def fake_retrieve(query, state):
        tool_queries.append((query, state["course_id"], state.get("subtopic_id")))
        return {
            "context": "[Source: transformers.txt]\nTransformer architecture was introduced in 2017.",
            "sources": [{
                "document_id": document_id,
                "subtopic_id": sub_id,
                "filename": "transformers.txt",
            }],
        }

    class FakeRouter:
        def __init__(self, **kwargs):
            pass

        def bind_tools(self, bound_tools):
            assert [tool.name for tool in bound_tools] == ["search_course_documents"]
            return self

        def invoke(self, messages):
            latest = next(m.content for m in reversed(messages) if isinstance(m, HumanMessage))
            query = "Explain the Transformer architecture" if latest == "Tell me more" else latest
            return AIMessage(
                content="",
                tool_calls=[{
                    "name": "search_course_documents",
                    "args": {"query": query},
                    "id": "search-1",
                }],
            )

    def fake_answer(messages):
        turn_count = sum(isinstance(m, HumanMessage) for m in messages)
        latest = next(m.content for m in reversed(messages) if isinstance(m, HumanMessage))
        has_context = "Transformer architecture" in messages[0].content
        return AIMessage(content=f"Turn {turn_count} | context={has_context} | Q={latest}")

    monkeypatch.setattr(nodes, "ChatGoogleGenerativeAI", FakeRouter)
    monkeypatch.setattr(nodes, "invoke_llm", fake_answer)
    monkeypatch.setattr(nodes, "retrieval_cache", NoCache())
    monkeypatch.setattr(tools, "retrieve_context", fake_retrieve)

    # A learner cannot chat with an unpublished course.
    assert client.post(
        f"/courses/{course_id}/chat",
        json={"message": "What is Transformer?"},
        headers=learner_a_headers,
    ).status_code == 404

    admin_chat = client.post(
        f"/courses/{course_id}/chat",
        json={"message": "What is Transformer?"},
        headers=admin_headers,
    )
    assert admin_chat.status_code == 200
    assert admin_chat.json()["sources"][0]["document_id"] == document_id

    client.post(
        f"/subtopics/{sub_id}/questions",
        json=sample_question_payload,
        headers=admin_headers,
    )
    assert client.patch(f"/courses/{course_id}/publish", headers=admin_headers).status_code == 200

    first = client.post(
        f"/courses/{course_id}/chat",
        json={"message": "When was Transformer introduced?"},
        headers=learner_a_headers,
    )
    assert first.status_code == 200
    conv_id = first.json()["conversation_id"]
    assert "Turn 1" in first.json()["answer"]
    assert "context=True" in first.json()["answer"]
    assert first.json()["sources"][0]["document_id"] == document_id

    second = client.post(
        f"/courses/{course_id}/chat",
        json={"message": "Tell me more", "conversation_id": conv_id},
        headers=learner_a_headers,
    )
    assert second.status_code == 200
    assert second.json()["conversation_id"] == conv_id
    assert "Turn 2" in second.json()["answer"]
    assert tool_queries[-1] == ("Explain the Transformer architecture", course_id, None)

    history = client.get(
        f"/courses/{course_id}/chat/{conv_id}/history",
        headers=learner_a_headers,
    )
    assert history.status_code == 200
    assert [m["role"] for m in history.json()["messages"]] == [
        "user", "assistant", "user", "assistant",
    ]

    assert client.post(
        f"/courses/{course_id}/chat",
        json={"message": "Hijack", "conversation_id": conv_id},
        headers=learner_b_headers,
    ).status_code == 404
    assert client.get(
        f"/courses/{course_id}/chat/{conv_id}/history",
        headers=learner_b_headers,
    ).status_code == 404

    conversations = client.get(
        f"/courses/{course_id}/conversations",
        headers=learner_a_headers,
    )
    assert conversations.status_code == 200
    assert [item["id"] for item in conversations.json()] == [conv_id]


def test_greeting_does_not_call_rag_tool(monkeypatch):
    from medha.workflow.rag_workflow.graph import run_course_rag_chat

    class FakeRouter:
        def __init__(self, **kwargs):
            pass

        def bind_tools(self, bound_tools):
            return self

        def invoke(self, messages):
            return AIMessage(content="Hello!")

    def unexpected_retrieval(query, state):
        raise AssertionError("A greeting should not trigger retrieval")

    monkeypatch.setattr(nodes, "ChatGoogleGenerativeAI", FakeRouter)
    monkeypatch.setattr(tools, "retrieve_context", unexpected_retrieval)
    answer, sources = run_course_rag_chat(1, 42, "greeting-test", "Hi")
    assert answer == "Hello!"
    assert sources == []


def test_agent_routing_failure_uses_deterministic_retrieval(monkeypatch):
    from medha.workflow.rag_workflow.graph import run_course_rag_chat

    def broken_router(**kwargs):
        raise RuntimeError("router unavailable")

    def fake_retrieve(query, state):
        assert query == "Explain the topic"
        assert state["course_id"] == 42
        return {
            "context": "[Source: notes.txt]\nThe topic is explained here.",
            "sources": [{"document_id": 7, "subtopic_id": 3, "filename": "notes.txt"}],
        }

    def fake_answer(messages):
        assert "The topic is explained here" in messages[0].content
        return AIMessage(content="The topic is explained in the course notes.")

    monkeypatch.setattr(nodes, "ChatGoogleGenerativeAI", broken_router)
    monkeypatch.setattr(nodes, "contextualize_query", lambda state: "Explain the topic")
    monkeypatch.setattr(nodes, "retrieve_context", fake_retrieve)
    monkeypatch.setattr(nodes, "invoke_llm", fake_answer)
    monkeypatch.setattr(nodes, "retrieval_cache", NoCache())

    answer, sources = run_course_rag_chat(1, 42, "fallback-test", "Explain the topic")
    assert answer == "The topic is explained in the course notes."
    assert sources == [{"document_id": 7, "subtopic_id": 3, "filename": "notes.txt"}]
