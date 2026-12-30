from sqlalchemy import select

from ...db.database import SessionLocal
from ...db.models import (
    AdaptiveQuizSession,
    AdaptiveQuizQuestion,
    AdaptiveQuizAnswer
)


def save_adaptive_question(
    session_id: int,
    learner_id: str,
    topic: str,
    difficulty: str,
    question_text: str,
    options: list[str],
    correct_answer: str,
    source_id: str | None = None
) -> dict:
    """Save a question and return learner-visible data."""

    if not question_text.strip():
        raise ValueError("Question text cannot be empty")

    if len(options) != 4 or len(set(options)) != 4:
        raise ValueError("Exactly four unique options are required")

    if correct_answer not in options:
        raise ValueError("Correct answer must match an option")

    if difficulty not in ("easy", "medium", "hard"):
        raise ValueError("Invalid difficulty")

    with SessionLocal() as db:
        session = db.scalar(
            select(AdaptiveQuizSession).where(
                AdaptiveQuizSession.id == session_id,
                AdaptiveQuizSession.learner_id == learner_id,
                AdaptiveQuizSession.status == "active"
            )
        )

        if session is None:
            raise ValueError("Active quiz session not found")

        if topic not in session.selected_topics:
            raise ValueError("Topic is not selected for this session")

        # Only one unanswered question may exist per session.
        unanswered = db.scalar(
            select(AdaptiveQuizQuestion.id)
            .outerjoin(
                AdaptiveQuizAnswer,
                AdaptiveQuizAnswer.question_id == AdaptiveQuizQuestion.id
            )
            .where(
                AdaptiveQuizQuestion.session_id == session_id,
                AdaptiveQuizAnswer.id.is_(None)
            )
            .limit(1)
        )

        if unanswered is not None:
            raise ValueError("Answer the current question first")

        question = AdaptiveQuizQuestion(
            session_id=session_id,
            topic=topic,
            difficulty=difficulty,
            question_text=question_text,
            options=options,
            correct_answer=correct_answer,
            source_id=source_id
        )

        db.add(question)
        db.commit()
        db.refresh(question)

        return {
            "question_id": question.id,
            "session_id": session_id,
            "topic": question.topic,
            "difficulty": question.difficulty,
            "question": question.question_text,
            "options": question.options,
            "source_id": question.source_id
        }


def get_adaptive_question(
    question_id: int,
    learner_id: str
) -> dict:
    """Retrieve a question without exposing its answer key."""

    with SessionLocal() as db:
        question = db.scalar(
            select(AdaptiveQuizQuestion)
            .join(
                AdaptiveQuizSession,
                AdaptiveQuizSession.id == AdaptiveQuizQuestion.session_id
            )
            .where(
                AdaptiveQuizQuestion.id == question_id,
                AdaptiveQuizSession.learner_id == learner_id
            )
        )

        if question is None:
            raise ValueError("Question not found")

        return {
            "question_id": question.id,
            "session_id": question.session_id,
            "topic": question.topic,
            "difficulty": question.difficulty,
            "question": question.question_text,
            "options": question.options,
            "source_id": question.source_id
        }