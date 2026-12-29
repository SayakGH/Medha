from langchain_core.messages import AIMessage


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

    client.post(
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

    class FakeLLM:
        def invoke(self, messages):
            turn_count = sum(1 for m in messages if m.type == "human")
            last_q = messages[-1].content
            system_text = messages[0].content
            has_context = "Transformer architecture" in system_text
            return AIMessage(
                content=f"Turn {turn_count} | context={has_context} | Q={last_q}"
            )

    monkeypatch.setattr(
        "medha.workflow.rag_workflow.nodes.get_chat_llm",
        lambda: FakeLLM(),
    )

    # Learner cannot chat with unpublished draft course
    assert (
        client.post(
            f"/courses/{course_id}/chat",
            json={"message": "What is Transformer?"},
            headers=learner_a_headers,
        ).status_code
        == 404
    )

    # Admin can chat with draft course
    admin_chat = client.post(
        f"/courses/{course_id}/chat",
        json={"message": "What is Transformer?"},
        headers=admin_headers,
    )
    assert admin_chat.status_code == 200
    assert admin_chat.json()["sources"][0]["filename"] == "transformers.txt"

    # Publish course so learners can chat
    client.post(
        f"/subtopics/{sub_id}/questions",
        json=sample_question_payload,
        headers=admin_headers,
    )
    assert (
        client.patch(f"/courses/{course_id}/publish", headers=admin_headers).status_code
        == 200
    )

    # First turn creates conversation_id
    turn1 = client.post(
        f"/courses/{course_id}/chat",
        json={"message": "When was Transformer introduced?"},
        headers=learner_a_headers,
    )
    assert turn1.status_code == 200
    conv_id = turn1.json()["conversation_id"]
    assert "Turn 1" in turn1.json()["answer"]
    assert "context=True" in turn1.json()["answer"]

    # Second turn with same conversation_id preserves history via SQLite SqliteSaver
    turn2 = client.post(
        f"/courses/{course_id}/chat",
        json={"message": "Tell me more", "conversation_id": conv_id},
        headers=learner_a_headers,
    )
    assert turn2.status_code == 200
    assert turn2.json()["conversation_id"] == conv_id
    assert "Turn 2" in turn2.json()["answer"]

    # History endpoint returns persisted messages
    history = client.get(
        f"/courses/{course_id}/chat/{conv_id}/history",
        headers=learner_a_headers,
    )
    assert history.status_code == 200
    msgs = history.json()["messages"]
    assert len(msgs) == 4
    assert msgs[0]["role"] == "user"
    assert msgs[1]["role"] == "assistant"

    # Another learner cannot access learner A's conversation_id
    assert (
        client.post(
            f"/courses/{course_id}/chat",
            json={"message": "Hijack", "conversation_id": conv_id},
            headers=learner_b_headers,
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/courses/{course_id}/chat/{conv_id}/history",
            headers=learner_b_headers,
        ).status_code
        == 404
    )

    # Conversations listing returns learner A's conversation
    convs = client.get(
        f"/courses/{course_id}/conversations",
        headers=learner_a_headers,
    )
    assert convs.status_code == 200
    assert len(convs.json()) == 1
    assert convs.json()[0]["id"] == conv_id
