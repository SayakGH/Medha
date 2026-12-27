def create_published_course_with_questions(client, admin_headers, sample_pdf_bytes):
    course_id = client.post(
        "/courses/",
        json={"title": "Assessment Course", "description": "Course for assessment"},
        headers=admin_headers,
    ).json()["id"]

    sub_id = client.post(
        f"/courses/{course_id}/subtopics",
        json={"title": "Core Concepts", "description": "Basics", "sequence_order": 1},
        headers=admin_headers,
    ).json()["id"]

    client.post(
        f"/subtopics/{sub_id}/documents",
        files={"file": ("core.pdf", sample_pdf_bytes, "application/pdf")},
        headers=admin_headers,
    )

    q1 = client.post(
        f"/subtopics/{sub_id}/questions",
        json={
            "question": "Q1?",
            "option_a": "A1",
            "option_b": "B1",
            "option_c": "C1",
            "option_d": "D1",
            "correct_option": "A",
            "explanation": "Exp 1",
            "difficulty": "easy",
        },
        headers=admin_headers,
    ).json()

    q2 = client.post(
        f"/subtopics/{sub_id}/questions",
        json={
            "question": "Q2?",
            "option_a": "A2",
            "option_b": "B2",
            "option_c": "C2",
            "option_d": "D2",
            "correct_option": "B",
            "explanation": "Exp 2",
            "difficulty": "medium",
        },
        headers=admin_headers,
    ).json()

    pub = client.patch(f"/courses/{course_id}/publish", headers=admin_headers)
    assert pub.status_code == 200
    return course_id, q1["id"], q2["id"]


def test_assessment_start_and_submit_flow(client, admin_headers, learner_a_headers, sample_pdf_bytes):
    course_id, q1_id, q2_id = create_published_course_with_questions(
        client, admin_headers, sample_pdf_bytes
    )

    assert client.post(f"/courses/{course_id}/assessment/start", headers=admin_headers).status_code == 403
    assert client.post("/courses/999999/assessment/start", headers=learner_a_headers).status_code == 404

    start_1 = client.post(f"/courses/{course_id}/assessment/start", headers=learner_a_headers)
    assert start_1.status_code == 200
    start_data = start_1.json()
    assert start_data["status"] == "in_progress"
    for q in start_data["questions"]:
        assert "correct_option" not in q

    start_2 = client.post(f"/courses/{course_id}/assessment/start", headers=learner_a_headers)
    assert start_2.status_code == 200
    assert start_2.json()["attempt_id"] == start_data["attempt_id"]

    dup_submit = client.post(
        f"/courses/{course_id}/assessment/submit",
        json={
            "answers": [
                {"question_id": q1_id, "selected_option": "A"},
                {"question_id": q1_id, "selected_option": "B"},
            ]
        },
        headers=learner_a_headers,
    )
    assert dup_submit.status_code == 422

    bad_opt = client.post(
        f"/courses/{course_id}/assessment/submit",
        json={"answers": [{"question_id": q1_id, "selected_option": "Z"}]},
        headers=learner_a_headers,
    )
    assert bad_opt.status_code == 422

    submit_1 = client.post(
        f"/courses/{course_id}/assessment/submit",
        json={"answers": [{"question_id": q1_id, "selected_option": "A"}]},
        headers=learner_a_headers,
    )
    assert submit_1.status_code == 200
    assert submit_1.json()["status"] == "submitted"

    submit_2 = client.post(
        f"/courses/{course_id}/assessment/submit",
        json={"answers": [{"question_id": q1_id, "selected_option": "A"}]},
        headers=learner_a_headers,
    )
    assert submit_2.status_code == 409

    start_after = client.post(f"/courses/{course_id}/assessment/start", headers=learner_a_headers)
    assert start_after.status_code == 409


def test_assessment_reports_learner_and_admin(client, admin_headers, learner_a, learner_a_headers, learner_b_headers, sample_pdf_bytes):
    course_id, q1_id, _ = create_published_course_with_questions(
        client, admin_headers, sample_pdf_bytes
    )

    assert client.get(f"/courses/{course_id}/assessment/report", headers=learner_a_headers).status_code == 404

    client.post(f"/courses/{course_id}/assessment/start", headers=learner_a_headers)
    client.post(
        f"/courses/{course_id}/assessment/submit",
        json={"answers": [{"question_id": q1_id, "selected_option": "A"}]},
        headers=learner_a_headers,
    )

    report_a = client.get(f"/courses/{course_id}/assessment/report", headers=learner_a_headers)
    assert report_a.status_code == 200
    data_a = report_a.json()
    assert data_a["learner_id"] == learner_a.id
    assert data_a["course_id"] == course_id

    assert client.get(f"/courses/{course_id}/assessment/report", headers=learner_b_headers).status_code == 404

    admin_report = client.get(
        f"/admin/courses/{course_id}/learners/{learner_a.id}/report",
        headers=admin_headers,
    )
    assert admin_report.status_code == 200
    assert admin_report.json()["learner_id"] == learner_a.id

    assert (
        client.get(
            f"/admin/courses/{course_id}/learners/{learner_a.id}/report",
            headers=learner_a_headers,
        ).status_code
        == 403
    )
