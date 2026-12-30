from datetime import datetime, timezone

from sqlalchemy import select

from medha.database import SessionLocal
from medha.models.practice import (
    PracticeSession,
    PracticeQuestion,
)


DIFFICULTY_LEVELS = ["easy", "medium", "hard"]


def adjust_difficulty(
    current_difficulty: str,
    recent_answers: list[bool],
) -> str:
    """
    Two consecutive correct answers: increase difficulty.
    Two consecutive incorrect answers: decrease difficulty.
    Mixed answers: maintain difficulty.
    """

    if current_difficulty not in DIFFICULTY_LEVELS:
        raise ValueError("Invalid difficulty")

    if len(recent_answers) < 2:
        return current_difficulty

    last_two = recent_answers[-2:]
    index = DIFFICULTY_LEVELS.index(current_difficulty)

    if all(last_two):
        index = min(index + 1, len(DIFFICULTY_LEVELS) - 1)

    elif not any(last_two):
        index = max(index - 1, 0)

    return DIFFICULTY_LEVELS[index]


def evaluate_adaptive_answer(
    session_id: str,
    learner_id: int,
    question_id: int,
    selected_answer: str,
) -> dict:
    """
    Evaluate an adaptive practice answer using MEDHA's
    existing PracticeSession and PracticeQuestion models.
    """

    if selected_answer not in {"A", "B", "C", "D"}:
        raise ValueError("Invalid answer option")

    with SessionLocal() as db:

        # 1. Validate active learner session
        session = db.scalar(
            select(PracticeSession).where(
                PracticeSession.id == session_id,
                PracticeSession.learner_id == learner_id,
                PracticeSession.status == "active",
            )
        )

        if session is None:
            raise ValueError("Active practice session not found")

        # 2. Retrieve question
        question = db.scalar(
            select(PracticeQuestion).where(
                PracticeQuestion.id == question_id,
                PracticeQuestion.session_id == session_id,
            )
        )

        if question is None:
            raise ValueError("Question not found in this session")

        # 3. Prevent duplicate submissions
        if question.answered_at is not None:
            raise ValueError("Question already answered")

        # 4. Ensure the learner answers the latest question
        latest_question = db.scalar(
            select(PracticeQuestion)
            .where(PracticeQuestion.session_id == session_id)
            .order_by(PracticeQuestion.position.desc())
            .limit(1)
        )

        if latest_question is None or latest_question.id != question_id:
            raise ValueError("Answer the current question")

        # 5. Evaluate answer
        is_correct = selected_answer == question.correct_option

        # 6. Retrieve previous answered question
        previous_question = db.scalar(
            select(PracticeQuestion)
            .where(
                PracticeQuestion.session_id == session_id,
                PracticeQuestion.answered_at.is_not(None),
            )
            .order_by(PracticeQuestion.position.desc())
            .limit(1)
        )

        recent_answers = []

        if previous_question is not None:
            recent_answers.append(
                bool(previous_question.is_correct)
            )

        recent_answers.append(is_correct)

        # 7. Calculate next difficulty
        next_level = adjust_difficulty(
            current_difficulty=session.current_difficulty,
            recent_answers=recent_answers,
        )

        # 8. Save answer
        question.selected_option = selected_answer
        question.is_correct = is_correct
        question.answered_at = datetime.now(timezone.utc)

        session.current_difficulty = next_level

        db.commit()

        # 9. Calculate session statistics
        answered_questions = db.scalars(
            select(PracticeQuestion).where(
                PracticeQuestion.session_id == session_id,
                PracticeQuestion.answered_at.is_not(None),
            )
        ).all()

        questions_answered = len(answered_questions)

        correct_answers = sum(
            item.is_correct is True
            for item in answered_questions
        )

        return {
            "session_id": session.id,
            "question_id": question.id,
            "is_correct": is_correct,
            "correct": is_correct,
            "explanation": question.explanation,
            "questions_answered": questions_answered,
            "answered_count": questions_answered,
            "correct_answers": correct_answers,
            "next_difficulty": next_level,
            "status": session.status,
        }