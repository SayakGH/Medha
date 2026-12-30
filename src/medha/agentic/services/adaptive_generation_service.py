import logging
from collections import Counter

from sqlalchemy.orm import Session

from medha.models.practice import (
    PracticeSession,
    PracticeQuestion,
)
from medha.models.subtopic import Subtopic
from medha.models.initial_quiz import InitialQuizQuestion

from .llm_question_service import generate_grounded_mcq
from .question_validation_service import is_similar_question


logger = logging.getLogger(__name__)


def generate_next_question(
    db: Session,
    session: PracticeSession,
) -> dict:
    """
    Generate the next MEDHA adaptive practice question.

    Features:
    - Learner-selected subtopics
    - Balanced topic selection
    - Adaptive difficulty
    - Gemini grounded generation
    - Previous-question awareness
    - Near-duplicate prevention
    - Predefined-question fallback

    Database persistence is handled by MEDHA's
    existing practice route.
    """

    # -----------------------------------------
    # 1. Validate active session
    # -----------------------------------------

    if session.status != "active":
        raise ValueError(
            "Practice session is not active"
        )

    selected_topics = list(
        dict.fromkeys(session.topic_ids or [])
    )

    if not selected_topics:
        raise ValueError(
            "No subtopics selected for practice"
        )

    # -----------------------------------------
    # 2. Retrieve question history
    # -----------------------------------------

    previous_questions = (
        db.query(PracticeQuestion)
        .filter(
            PracticeQuestion.session_id == session.id
        )
        .order_by(PracticeQuestion.position)
        .all()
    )

    # Prevent generating another question while
    # the current question remains unanswered.
    if previous_questions:

        latest = previous_questions[-1]

        if latest.answered_at is None:
            raise ValueError(
                "An unanswered practice question already exists"
            )

    existing_question_texts = [
        question.question
        for question in previous_questions
    ]

    # -----------------------------------------
    # 3. Balance selected subtopics
    # -----------------------------------------

    topic_counts = Counter(
        question.subtopic_id
        for question in previous_questions
    )

    ordered_topics = sorted(
        selected_topics,
        key=lambda topic_id: (
            topic_counts[topic_id],
            selected_topics.index(topic_id),
        )
    )

    difficulty = session.current_difficulty

    # -----------------------------------------
    # 4. Primary: Gemini generation
    # -----------------------------------------

    for subtopic_id in ordered_topics:

        subtopic = db.get(
            Subtopic,
            subtopic_id,
        )

        if (
            subtopic is None
            or subtopic.course_id != session.course_id
        ):
            continue

        try:

            generated = generate_grounded_mcq(
                db=db,
                course_id=session.course_id,
                subtopic_id=subtopic_id,
                difficulty=difficulty,
                existing_questions=existing_question_texts,
            )

            question_text = generated["question"]

            # Additional duplicate protection.
            is_duplicate = any(
                is_similar_question(
                    question_text,
                    existing_question,
                )
                for existing_question in existing_question_texts
            )

            if is_duplicate:

                logger.warning(
                    "Similar question rejected for subtopic %s",
                    subtopic_id,
                )

                continue

            logger.info(
                "Gemini question generated for subtopic %s",
                subtopic_id,
            )

            return generated

        except Exception as exc:

            logger.warning(
                "Gemini generation failed for subtopic %s: %s",
                subtopic_id,
                type(exc).__name__,
            )

    # -----------------------------------------
    # 5. Fallback: MEDHA predefined questions
    # -----------------------------------------

    logger.info(
        "Attempting predefined-question fallback"
    )

    for subtopic_id in ordered_topics:

        fallback_questions = (
            db.query(InitialQuizQuestion)
            .join(
                Subtopic,
                InitialQuizQuestion.subtopic_id == Subtopic.id,
            )
            .filter(
                Subtopic.course_id == session.course_id,
                InitialQuizQuestion.subtopic_id == subtopic_id,
                InitialQuizQuestion.difficulty == difficulty,
            )
            .order_by(InitialQuizQuestion.id)
            .all()
        )

        for question in fallback_questions:

            # Prevent repeating or paraphrasing
            # questions already used in this session.
            is_duplicate = any(
                is_similar_question(
                    question.question,
                    existing_question,
                )
                for existing_question in existing_question_texts
            )

            if is_duplicate:

                logger.info(
                    "Skipping duplicate fallback question %s",
                    question.id,
                )

                continue

            logger.info(
                "Using predefined fallback question %s",
                question.id,
            )

            return {
                "question": question.question,
                "option_a": question.option_a,
                "option_b": question.option_b,
                "option_c": question.option_c,
                "option_d": question.option_d,
                "correct_option": question.correct_option,
                "explanation": question.explanation or "",
                "source_id": f"INITIAL-{question.id}",
                "subtopic_id": subtopic_id,
                "difficulty": question.difficulty,
            }

    # -----------------------------------------
    # 6. No suitable question available
    # -----------------------------------------

    raise ValueError(
        "No new practice questions are currently available"
    )