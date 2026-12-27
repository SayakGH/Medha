def test_create_subtopic_success_and_validation(client, admin_headers, learner_a_headers, draft_course):
    course_id = draft_course["id"]

    created = client.post(
        f"/courses/{course_id}/subtopics",
        json={"title": "Embeddings", "description": "Vector reps", "sequence_order": 1},
        headers=admin_headers,
    )
    assert created.status_code == 201
    assert created.json()["course_id"] == course_id

    assert (
        client.post(
            "/courses/999999/subtopics",
            json={"title": "X", "description": "Y", "sequence_order": 1},
            headers=admin_headers,
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/courses/{course_id}/subtopics",
            json={"title": "X", "description": "Y", "sequence_order": 0},
            headers=admin_headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/courses/{course_id}/subtopics",
            json={"title": "X", "description": "Y", "sequence_order": 1},
            headers=learner_a_headers,
        ).status_code
        == 403
    )


def test_list_subtopics_sorted_and_visibility(client, admin_headers, learner_a_headers, draft_course):
    course_id = draft_course["id"]

    empty = client.get(f"/courses/{course_id}/subtopics", headers=admin_headers)
    assert empty.status_code == 200
    assert empty.json() == []

    client.post(
        f"/courses/{course_id}/subtopics",
        json={"title": "Second", "description": "B", "sequence_order": 2},
        headers=admin_headers,
    )
    client.post(
        f"/courses/{course_id}/subtopics",
        json={"title": "First", "description": "A", "sequence_order": 1},
        headers=admin_headers,
    )

    listed = client.get(f"/courses/{course_id}/subtopics", headers=admin_headers)
    assert listed.status_code == 200
    titles = [item["title"] for item in listed.json()]
    assert titles == ["First", "Second"]

    assert client.get(f"/courses/{course_id}/subtopics", headers=learner_a_headers).status_code == 404
    assert client.get("/courses/999999/subtopics", headers=admin_headers).status_code == 404


def test_get_subtopic_by_id(client, admin_headers, learner_a_headers, subtopic):
    sub_id = subtopic["id"]

    admin_get = client.get(f"/subtopics/{sub_id}", headers=admin_headers)
    assert admin_get.status_code == 200
    assert admin_get.json()["course_id"] == subtopic["course_id"]

    assert client.get(f"/subtopics/{sub_id}", headers=learner_a_headers).status_code == 404
    assert client.get("/subtopics/999999", headers=admin_headers).status_code == 404


def test_patch_subtopic(client, admin_headers, learner_a_headers, subtopic):
    sub_id = subtopic["id"]

    patched = client.patch(
        f"/subtopics/{sub_id}",
        json={"title": "Updated Prompting"},
        headers=admin_headers,
    )
    assert patched.status_code == 200
    assert patched.json()["title"] == "Updated Prompting"
    assert patched.json()["sequence_order"] == subtopic["sequence_order"]

    assert client.patch(f"/subtopics/{sub_id}", json={"title": ""}, headers=admin_headers).status_code == 422
    assert client.patch(f"/subtopics/{sub_id}", json={"sequence_order": 0}, headers=admin_headers).status_code == 422
    assert client.patch("/subtopics/999999", json={"title": "None"}, headers=admin_headers).status_code == 404
    assert client.patch(f"/subtopics/{sub_id}", json={"title": "Hack"}, headers=learner_a_headers).status_code == 403
