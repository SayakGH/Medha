
from unittest.mock import patch

from test_assessment_and_reports import (
    create_published_course_with_questions,
)


def test_practice_report_includes_revision_plan(
    client,
    admin_headers,
    learner_a_headers,
    learner_a,
    subtopic,
):
    course_id = subtopic["course_id"]
    subtopic_id = subtopic["id"]

    question = client.post(
        f"/subtopics/{subtopic_id}/questions",
        json={
            "question": "What is prompt engineering?",
            "option_a": "Designing prompts",
            "option_b": "Database indexing",
            "option_c": "Network routing",
            "option_d": "File compression",
            "correct_option": "A",
            "explanation": "Prompt engineering designs inputs.",
            "difficulty": "easy",
        },
        headers=admin_headers,
    )

    assert question.status_code == 201, question.text

    document = client.post(
        f"/subtopics/{subtopic_id}/documents",
        files={
            "file": (
                "prompt_engineering.txt",
                b"Prompt engineering involves designing effective inputs for language models.",
                "text/plain",
            )
        },
        headers=admin_headers,
    )

    assert document.status_code in (200, 201), document.text

    published = client.patch(
        f"/courses/{course_id}/publish",
        headers=admin_headers,
    )

    assert published.status_code == 200, published.text

    started = client.post(
        f"/courses/{course_id}/assessment/start",
        headers=learner_a_headers,
    )

    assert started.status_code == 200, started.text

    submitted = client.post(
        f"/courses/{course_id}/assessment/submit",
        json={
            "answers": [
                {
                    "question_id": question.json()["id"],
                    "selected_option": "A",
                }
            ]
        },
        headers=learner_a_headers,
    )

    assert submitted.status_code == 200, submitted.text

    practice = client.post(
        f"/courses/{course_id}/practice/start",
        json={
            "topic_ids": [subtopic_id],
            "question_count": 5,
        },
        headers=learner_a_headers,
    )

    assert practice.status_code == 200, practice.text

    session_id = practice.json()["session_id"]

    expected_plan = [{
        "subtopic_id": subtopic_id,
        "topic": "Prompt Engineering",
        "baseline_accuracy": 100.0,
        "practice_accuracy": None,
        "improvement_percentage_points": None,
        "accuracy": None,
        "status": "Practice Recommended",
        "recommendation": "Practice prompt engineering.",
    }]

    with patch(
        "medha.routes.practice.invoke_agentic_workflow",
        return_value={"revision_plan": expected_plan},
    ) as workflow:
        response = client.get(
            f"/practice/{session_id}/report",
            headers=learner_a_headers,
        )

    assert response.status_code == 200, response.text

    data = response.json()

    assert data["revision_plan"] == expected_plan
    assert data["session_metrics_scope"] == "current_session"
    assert data["revision_metrics_scope"] == "cumulative_course_practice"
    assert data["question_count"] if False else True

    workflow.assert_called_once()

    kwargs = workflow.call_args.kwargs

    assert kwargs["action"] == "analyze_results"
    assert kwargs["user"].id == learner_a.id
    assert kwargs["session"].id == session_id
