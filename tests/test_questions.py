def test_create_question_success_and_validation(client, admin_headers, learner_a_headers, subtopic, sample_question_payload):
    sub_id = subtopic["id"]

    created = client.post(
        f"/subtopics/{sub_id}/questions",
        json=sample_question_payload,
        headers=admin_headers,
    )
    assert created.status_code == 201
    assert created.json()["correct_option"] == "A"

    invalid = {**sample_question_payload, "correct_option": "Z"}
    assert client.post(f"/subtopics/{sub_id}/questions", json=invalid, headers=admin_headers).status_code == 422

    assert client.post("/subtopics/999999/questions", json=sample_question_payload, headers=admin_headers).status_code == 404
    assert client.post(f"/subtopics/{sub_id}/questions", json=sample_question_payload, headers=learner_a_headers).status_code == 403


def test_bulk_create_questions_atomic(client, admin_headers, learner_a_headers, subtopic, sample_question_payload):
    sub_id = subtopic["id"]
    q2 = {**sample_question_payload, "question": "Second question?", "correct_option": "B"}

    bulk = client.post(
        f"/subtopics/{sub_id}/questions/bulk",
        json={"questions": [sample_question_payload, q2]},
        headers=admin_headers,
    )
    assert bulk.status_code == 201
    assert len(bulk.json()) == 2

    bad_bulk = client.post(
        f"/subtopics/{sub_id}/questions/bulk",
        json={"questions": [sample_question_payload, {**q2, "difficulty": "impossible"}]},
        headers=admin_headers,
    )
    assert bad_bulk.status_code == 422

    listed = client.get(f"/subtopics/{sub_id}/questions", headers=admin_headers)
    assert len(listed.json()) == 2

    assert client.post(f"/subtopics/{sub_id}/questions/bulk", json={"questions": []}, headers=admin_headers).status_code == 422
    assert client.post(f"/subtopics/{sub_id}/questions/bulk", json={"questions": [sample_question_payload]}, headers=learner_a_headers).status_code == 403


def test_list_patch_and_delete_questions(client, admin_headers, learner_a_headers, subtopic, sample_question_payload):
    sub_id = subtopic["id"]

    assert client.get(f"/subtopics/{sub_id}/questions", headers=admin_headers).json() == []
    assert client.get(f"/subtopics/{sub_id}/questions", headers=learner_a_headers).status_code == 403

    created = client.post(
        f"/subtopics/{sub_id}/questions",
        json=sample_question_payload,
        headers=admin_headers,
    ).json()
    q_id = created["id"]

    patched = client.patch(
        f"/questions/{q_id}",
        json={"difficulty": "hard"},
        headers=admin_headers,
    )
    assert patched.status_code == 200
    assert patched.json()["difficulty"] == "hard"
    assert patched.json()["question"] == sample_question_payload["question"]

    assert client.patch(f"/questions/{q_id}", json={"difficulty": "hard"}, headers=learner_a_headers).status_code == 403
    assert client.patch("/questions/999999", json={"difficulty": "hard"}, headers=admin_headers).status_code == 404

    assert client.delete(f"/questions/{q_id}", headers=learner_a_headers).status_code == 403
    assert client.delete(f"/questions/{q_id}", headers=admin_headers).status_code == 204
    assert client.delete(f"/questions/{q_id}", headers=admin_headers).status_code == 404
    assert client.get(f"/subtopics/{sub_id}/questions", headers=admin_headers).json() == []


def test_initial_quiz_draft_hidden_and_admin_forbidden(client, admin_headers, learner_a_headers, draft_course):
    assert client.get(f"/courses/{draft_course['id']}/initial-quiz", headers=learner_a_headers).status_code == 404
    assert client.get(f"/courses/{draft_course['id']}/initial-quiz", headers=admin_headers).status_code == 403
