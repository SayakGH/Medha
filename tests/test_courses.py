def test_create_course_admin_success(client, admin_headers, admin_user):
    response = client.post(
        "/courses/",
        json={
            "title": "Machine Learning",
            "description": "Intro to ML",
            "created_by": 9999,
            "is_published": True,
        },
        headers=admin_headers,
    )
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Machine Learning"
    assert data["description"] == "Intro to ML"
    assert data["created_by"] == admin_user.id
    assert data["is_published"] is False


def test_create_course_permissions_and_validation(client, admin_headers, learner_a_headers):
    assert client.post("/courses/", json={"title": "Test", "description": "Desc"}).status_code == 401
    assert (
        client.post(
            "/courses/",
            json={"title": "Test", "description": "Desc"},
            headers=learner_a_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/courses/",
            json={"title": "", "description": "Desc"},
            headers=admin_headers,
        ).status_code
        == 422
    )


def test_list_courses_visibility(client, admin_headers, learner_a_headers, draft_course):
    assert client.get("/courses/").status_code == 401

    admin_list = client.get("/courses/", headers=admin_headers)
    assert admin_list.status_code == 200
    assert any(c["id"] == draft_course["id"] for c in admin_list.json())

    learner_list = client.get("/courses/", headers=learner_a_headers)
    assert learner_list.status_code == 200
    assert learner_list.json() == []


def test_get_course_by_id(client, admin_headers, learner_a_headers, draft_course):
    admin_get = client.get(f"/courses/{draft_course['id']}", headers=admin_headers)
    assert admin_get.status_code == 200
    assert admin_get.json()["id"] == draft_course["id"]

    learner_get = client.get(f"/courses/{draft_course['id']}", headers=learner_a_headers)
    assert learner_get.status_code == 404

    unknown = client.get("/courses/999999", headers=admin_headers)
    assert unknown.status_code == 404

    malformed = client.get("/courses/abc", headers=admin_headers)
    assert malformed.status_code == 422


def test_patch_course_partial_updates_and_permissions(client, admin_headers, learner_a_headers, draft_course):
    course_id = draft_course["id"]

    patch_title = client.patch(
        f"/courses/{course_id}",
        json={"title": "AI Engineering Updated"},
        headers=admin_headers,
    )
    assert patch_title.status_code == 200
    assert patch_title.json()["title"] == "AI Engineering Updated"
    assert patch_title.json()["description"] == draft_course["description"]

    patch_desc = client.patch(
        f"/courses/{course_id}",
        json={"description": "Updated description"},
        headers=admin_headers,
    )
    assert patch_desc.status_code == 200
    assert patch_desc.json()["title"] == "AI Engineering Updated"
    assert patch_desc.json()["description"] == "Updated description"

    assert (
        client.patch(
            f"/courses/{course_id}",
            json={"title": ""},
            headers=admin_headers,
        ).status_code
        == 422
    )
    assert (
        client.patch(
            "/courses/999999",
            json={"title": "Missing"},
            headers=admin_headers,
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/courses/{course_id}",
            json={"title": "Hack"},
            headers=learner_a_headers,
        ).status_code
        == 403
    )
