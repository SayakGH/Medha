from medha.models.document import Document


def test_publish_waits_for_document_ingestion(
    client, admin_headers, draft_course, sample_question_payload, db_session, monkeypatch
):
    monkeypatch.setattr("medha.routes.documents.ingest_document", lambda *_: None)
    course_id = draft_course["id"]
    subtopic_id = client.post(
        f"/courses/{course_id}/subtopics",
        json={"title": "Notes", "sequence_order": 1},
        headers=admin_headers,
    ).json()["id"]
    document_id = client.post(
        f"/subtopics/{subtopic_id}/documents",
        files={"file": ("notes.txt", b"Usable course notes.", "text/plain")},
        headers=admin_headers,
    ).json()["id"]
    client.post(
        f"/subtopics/{subtopic_id}/questions",
        json=sample_question_payload,
        headers=admin_headers,
    )

    document = db_session.get(Document, document_id)
    for ingestion_status in ("pending", "processing", "failed"):
        document.ingestion_status = ingestion_status
        db_session.commit()
        status_response = client.get(
            f"/courses/{course_id}/publish-status", headers=admin_headers
        )
        assert status_response.json()["can_publish"] is False
        assert status_response.json()["subtopics"][0]["issues"] == [
            f"Document {document_id} is not ready (ingestion status: {ingestion_status})"
        ]
        assert client.patch(
            f"/courses/{course_id}/publish", headers=admin_headers
        ).status_code == 400

    document.ingestion_status = "completed"
    db_session.commit()
    assert client.patch(
        f"/courses/{course_id}/publish", headers=admin_headers
    ).status_code == 200


def test_publish_status_checks_completeness(client, admin_headers, learner_a_headers, draft_course, sample_question_payload):
    course_id = draft_course["id"]

    assert client.get(f"/courses/{course_id}/publish-status", headers=learner_a_headers).status_code == 403
    assert client.get("/courses/999999/publish-status", headers=admin_headers).status_code == 404

    no_subtopics = client.get(f"/courses/{course_id}/publish-status", headers=admin_headers)
    assert no_subtopics.status_code == 200
    assert no_subtopics.json()["can_publish"] is False

    sub_id = client.post(
        f"/courses/{course_id}/subtopics",
        json={"title": "Subtopic 1", "description": "Desc", "sequence_order": 1},
        headers=admin_headers,
    ).json()["id"]

    no_doc = client.get(f"/courses/{course_id}/publish-status", headers=admin_headers)
    assert no_doc.json()["can_publish"] is False

    client.post(
        f"/subtopics/{sub_id}/documents",
        files={"file": ("doc.txt", b"Course notes for this subtopic.", "text/plain")},
        headers=admin_headers,
    )

    no_question = client.get(f"/courses/{course_id}/publish-status", headers=admin_headers)
    assert no_question.json()["can_publish"] is False

    client.post(
        f"/subtopics/{sub_id}/questions",
        json=sample_question_payload,
        headers=admin_headers,
    )

    ready = client.get(f"/courses/{course_id}/publish-status", headers=admin_headers)
    assert ready.status_code == 200
    assert ready.json()["can_publish"] is True


def test_publish_course_and_immutability_locking(client, admin_headers, learner_a_headers, draft_course, sample_pdf_bytes, sample_question_payload):
    course_id = draft_course["id"]

    assert client.patch(f"/courses/{course_id}/publish", headers=admin_headers).status_code == 400
    assert client.patch(f"/courses/{course_id}/publish", headers=learner_a_headers).status_code == 403
    assert client.patch("/courses/999999/publish", headers=admin_headers).status_code == 404

    sub_id = client.post(
        f"/courses/{course_id}/subtopics",
        json={"title": "Subtopic 1", "description": "Desc", "sequence_order": 1},
        headers=admin_headers,
    ).json()["id"]

    doc_id = client.post(
        f"/subtopics/{sub_id}/documents",
        files={"file": ("doc.txt", b"Course notes for this subtopic.", "text/plain")},
        headers=admin_headers,
    ).json()["id"]

    q_id = client.post(
        f"/subtopics/{sub_id}/questions",
        json=sample_question_payload,
        headers=admin_headers,
    ).json()["id"]

    published = client.patch(f"/courses/{course_id}/publish", headers=admin_headers)
    assert published.status_code == 200
    assert published.json()["is_published"] is True

    re_publish = client.patch(f"/courses/{course_id}/publish", headers=admin_headers)
    assert re_publish.status_code == 200

    learner_quiz = client.get(f"/courses/{course_id}/initial-quiz", headers=learner_a_headers)
    assert learner_quiz.status_code == 200
    for q in learner_quiz.json():
        assert "correct_option" not in q
        assert "explanation" not in q

    assert client.patch(f"/courses/{course_id}", json={"title": "Locked"}, headers=admin_headers).status_code == 409
    assert client.post(f"/courses/{course_id}/subtopics", json={"title": "S2", "description": "D", "sequence_order": 2}, headers=admin_headers).status_code == 409
    assert client.patch(f"/subtopics/{sub_id}", json={"title": "Locked"}, headers=admin_headers).status_code == 409
    assert client.post(f"/subtopics/{sub_id}/documents", files={"file": ("d2.pdf", sample_pdf_bytes, "application/pdf")}, headers=admin_headers).status_code == 409
    assert client.delete(f"/documents/{doc_id}", headers=admin_headers).status_code == 409
    assert client.post(f"/subtopics/{sub_id}/questions", json=sample_question_payload, headers=admin_headers).status_code == 409
    assert client.post(f"/subtopics/{sub_id}/questions/bulk", json={"questions": [sample_question_payload]}, headers=admin_headers).status_code == 409
    assert client.patch(f"/questions/{q_id}", json={"difficulty": "hard"}, headers=admin_headers).status_code == 409
    assert client.delete(f"/questions/{q_id}", headers=admin_headers).status_code == 409

    v2 = client.post(
        "/courses/",
        json={"title": "AI Engineering v2", "description": "Second version"},
        headers=admin_headers,
    )
    assert v2.status_code == 201
    assert v2.json()["id"] != course_id
    assert v2.json()["is_published"] is False
