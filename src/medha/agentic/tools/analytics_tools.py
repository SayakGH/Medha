from typing import Optional
from sqlalchemy import select

from ...db.database import SessionLocal
from ...db.models import QuizAttempt


def calculate_weighted_accuracy(
    attempts: list[dict]
) -> Optional[float]:
    """
    Calculate weighted accuracy across quiz attempts.

    Each attempt must contain:
    - correct: number of correct answers
    - questions: total questions
    """

    total_correct = 0
    total_questions = 0

    for attempt in attempts:
        correct = attempt["correct"]
        questions = attempt["questions"]

        if (
            not isinstance(correct, int)
            or isinstance(correct, bool)
            or not isinstance(questions, int)
            or isinstance(questions, bool)
            or questions <= 0
            or correct < 0
            or correct > questions
        ):
            raise ValueError("Invalid quiz attempt")

        total_correct += correct
        total_questions += questions

    if total_questions == 0:
        return None

    return round(
        (total_correct / total_questions) * 100,
        2
    )


def classify_revision_status(
    accuracy: Optional[float]
) -> str:
    """
    Classify topic accuracy using project thresholds.
    """

    if accuracy is None:
        return "No Attempts"

    if not 0 <= accuracy <= 100:
        raise ValueError("Accuracy must be between 0 and 100")

    if accuracy < 60:
        return "Review Needed"

    if accuracy < 80:
        return "Practice Recommended"

    return "On Track"

def save_quiz_attempt(
    learner_id: str,
    course_id: str,
    topic: str,
    correct: int,
    questions: int
) -> int:
    """Save a synthetic quiz attempt and return its ID."""

    if not learner_id or not course_id or not topic:
        raise ValueError("Learner, course and topic are required")

    if (
        type(correct) is not int
        or type(questions) is not int
        or questions <= 0
        or correct < 0
        or correct > questions
    ):
        raise ValueError("Invalid quiz score")

    with SessionLocal() as db:
        attempt = QuizAttempt(
            learner_id=learner_id,
            course_id=course_id,
            topic=topic,
            correct=correct,
            questions=questions
        )

        db.add(attempt)
        db.commit()
        db.refresh(attempt)

        return attempt.id


def get_quiz_history(
    learner_id: str,
    course_id: str
) -> dict[str, list[dict]]:
    """Retrieve quiz attempts grouped by topic."""

    if not learner_id or not course_id:
        raise ValueError("Learner and course are required")

    with SessionLocal() as db:
        statement = (
            select(QuizAttempt)
            .where(
                QuizAttempt.learner_id == learner_id,
                QuizAttempt.course_id == course_id
            )
            .order_by(QuizAttempt.id)
        )

        attempts = db.scalars(statement).all()

        history = {}

        for attempt in attempts:
            history.setdefault(attempt.topic, []).append({
                "correct": attempt.correct,
                "questions": attempt.questions
            })

        return history

def select_priority_topic(
    selected_topics: list[str],
    topic_progress: list[dict]
) -> str:
    """
    Select the weakest topic from the learner's chosen topics.

    Priority:
    1. Lowest combined accuracy
    2. Unassessed topics
    3. Original selection order
    """

    if not selected_topics:
        raise ValueError("No topics selected")

    progress_map = {
        item["topic"]: item
        for item in topic_progress
    }

    def priority(topic: str):
        progress = progress_map.get(topic)

        if progress is None:
            return (1, 0)

        accuracy = progress.get("combined_accuracy")

        if accuracy is None:
            return (1, 0)

        return (0, accuracy)

    return min(
        selected_topics,
        key=priority
    )

def select_balanced_topic(
    selected_topics: list[str],
    topic_progress: list[dict],
    session_topic_counts: dict[str, int]
) -> str:
    """
    Select the next adaptive quiz topic.

    Rules:
    1. Give every selected topic practice opportunities.
    2. Prioritize topics with fewer questions in this session.
    3. When counts are equal, prioritize lower accuracy.
    4. Preserve original topic order for ties.
    """

    if not selected_topics:
        raise ValueError("No topics selected")

    progress_map = {
        item["topic"]: item
        for item in topic_progress
    }

    def topic_priority(topic: str):
        count = session_topic_counts.get(topic, 0)

        progress = progress_map.get(topic, {})
        accuracy = progress.get("combined_accuracy")

        if accuracy is None:
            accuracy = 0.0

        return (count, accuracy)

    return min(
        selected_topics,
        key=topic_priority
    )