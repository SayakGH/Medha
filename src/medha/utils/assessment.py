
from sqlalchemy.orm import selectinload

from medha.models.assessment import InitialQuizAttempt
from medha.schemas.assessment import AssessmentStartResponse


def get_attempt(db, learner_id, course_id):

    return (
        db.query(InitialQuizAttempt)
        .options(
            selectinload(InitialQuizAttempt.answers)
        )
        .filter(
            InitialQuizAttempt.learner_id == learner_id,
            InitialQuizAttempt.course_id == course_id
        )
        .first()
    )


def build_start_response(attempt):

    questions = []

    for answer in attempt.answers:

        snapshot = answer.question_snapshot

        questions.append({
            "id": answer.question_id,
            "subtopic_id": answer.subtopic_id,
            "question": snapshot["question"],
            "option_a": snapshot["option_a"],
            "option_b": snapshot["option_b"],
            "option_c": snapshot["option_c"],
            "option_d": snapshot["option_d"]
        })

    return AssessmentStartResponse(
        attempt_id=attempt.id,
        course_id=attempt.course_id,
        status=attempt.status,
        total_questions=len(questions),
        questions=questions
    )