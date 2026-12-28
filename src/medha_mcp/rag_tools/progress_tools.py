from sqlalchemy.orm import selectinload

from medha.database import SessionLocal
from medha.models.course import Course
from medha.models.assessment import InitialQuizAttempt
from medha.services.assessment_service import generate_assessment_report


def get_learner_progress(course_id: int, learner_id: int) -> dict:
    """Retrieve a learner's completed initial assessment report."""

    with SessionLocal() as db:

        course = db.query(Course).filter(
            Course.id == course_id
        ).first()

        if not course:
            return {"error": "Course not found"}

        attempt = (
            db.query(InitialQuizAttempt)
            .options(selectinload(InitialQuizAttempt.answers))
            .filter(
                InitialQuizAttempt.course_id == course_id,
                InitialQuizAttempt.learner_id == learner_id,
                InitialQuizAttempt.status == "submitted"
            )
            .first()
        )

        if not attempt:
            return {"message": "Initial assessment not completed"}

        report = generate_assessment_report(attempt, course)

        return report.model_dump(mode="json")