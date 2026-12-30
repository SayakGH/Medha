from sqlalchemy import select

from ...db.database import SessionLocal
from ...db.models import AdaptiveQuizSession
from datetime import datetime, timezone

def create_adaptive_session(
    learner_id: str,
    course_id: str,
    selected_topics: list[str]
) -> dict:
    """
    Create a new adaptive quiz session.
    """

    if not learner_id or not course_id:
        raise ValueError("Learner and course are required")

    topics = list(dict.fromkeys(
        topic.strip()
        for topic in selected_topics
        if isinstance(topic, str) and topic.strip()
    ))

    if not topics:
        raise ValueError("Select at least one topic")

    with SessionLocal() as db:
        session = AdaptiveQuizSession(
            learner_id=learner_id,
            course_id=course_id,
            selected_topics=topics,
            current_difficulty="medium",
            questions_answered=0,
            correct_answers=0,
            status="active"
        )

        db.add(session)
        db.commit()
        db.refresh(session)

        return {
            "session_id": session.id,
            "learner_id": session.learner_id,
            "course_id": session.course_id,
            "selected_topics": session.selected_topics,
            "current_difficulty": session.current_difficulty,
            "questions_answered": session.questions_answered,
            "correct_answers": session.correct_answers,
            "status": session.status
        }


def get_adaptive_session(
    session_id: int,
    learner_id: str
) -> dict:
    """
    Retrieve an adaptive session belonging to a learner.
    """

    with SessionLocal() as db:
        statement = select(AdaptiveQuizSession).where(
            AdaptiveQuizSession.id == session_id,
            AdaptiveQuizSession.learner_id == learner_id
        )

        session = db.scalar(statement)

        if session is None:
            raise ValueError("Adaptive session not found")

        return {
            "session_id": session.id,
            "learner_id": session.learner_id,
            "course_id": session.course_id,
            "selected_topics": session.selected_topics,
            "current_difficulty": session.current_difficulty,
            "questions_answered": session.questions_answered,
            "correct_answers": session.correct_answers,
            "status": session.status
        }


def stop_adaptive_session(
    session_id: int,
    learner_id: str
) -> dict:
    """
    Manually stop an active adaptive quiz session.
    """

    with SessionLocal() as db:
        session = db.scalar(
            select(AdaptiveQuizSession).where(
                AdaptiveQuizSession.id == session_id,
                AdaptiveQuizSession.learner_id == learner_id
            )
        )

        if session is None:
            raise ValueError("Adaptive session not found")

        if session.status != "active":
            raise ValueError("Session is already finished")

        session.status = "stopped"
        session.ended_at = datetime.now(timezone.utc)

        db.commit()

        return {
            "session_id": session.id,
            "status": session.status,
            "questions_answered": session.questions_answered,
            "correct_answers": session.correct_answers
        }

def update_adaptive_topics(
    session_id: int,
    learner_id: str,
    selected_topics: list[str]
) -> dict:
    """
    Update selected subtopics for an active adaptive session.
    """

    topics = list(dict.fromkeys(
        topic.strip()
        for topic in selected_topics
        if isinstance(topic, str) and topic.strip()
    ))

    if not topics:
        raise ValueError("Select at least one subtopic")

    with SessionLocal() as db:

        session = db.scalar(
            select(AdaptiveQuizSession).where(
                AdaptiveQuizSession.id == session_id,
                AdaptiveQuizSession.learner_id == learner_id,
                AdaptiveQuizSession.status == "active"
            )
        )

        if session is None:
            raise ValueError("Active adaptive session not found")

        session.selected_topics = topics

        db.commit()
        db.refresh(session)

        return {
            "session_id": session.id,
            "selected_topics": session.selected_topics,
            "status": session.status
        }