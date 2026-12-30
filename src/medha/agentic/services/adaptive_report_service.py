from collections import defaultdict

from sqlalchemy import select

from ...db.database import SessionLocal
from ...db.models import (
    AdaptiveQuizSession,
    AdaptiveQuizQuestion,
    AdaptiveQuizAnswer,
)

from ..tools.analytics_tools import classify_revision_status


def get_adaptive_report(
    session_id: int,
    learner_id: str
) -> dict:
    """
    Generate a performance report from stored adaptive answers.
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

        records = db.execute(
            select(
                AdaptiveQuizQuestion.topic,
                AdaptiveQuizQuestion.difficulty,
                AdaptiveQuizAnswer.is_correct
            )
            .join(
                AdaptiveQuizAnswer,
                AdaptiveQuizAnswer.question_id == AdaptiveQuizQuestion.id
            )
            .where(
                AdaptiveQuizQuestion.session_id == session_id
            )
        ).all()

        topic_stats = defaultdict(
            lambda: {"correct": 0, "questions": 0}
        )

        difficulty_stats = defaultdict(
            lambda: {"correct": 0, "questions": 0}
        )

        for topic, difficulty, is_correct in records:

            topic_stats[topic]["questions"] += 1
            difficulty_stats[difficulty]["questions"] += 1

            if is_correct:
                topic_stats[topic]["correct"] += 1
                difficulty_stats[difficulty]["correct"] += 1

        def summarize(stats):
            result = []

            for name, values in stats.items():

                accuracy = round(
                    values["correct"] / values["questions"] * 100,
                    2
                )

                result.append({
                    "name": name,
                    "correct": values["correct"],
                    "questions": values["questions"],
                    "accuracy": accuracy,
                    "status": classify_revision_status(accuracy)
                })

            return result

        overall_accuracy = (
            round(
                session.correct_answers
                / session.questions_answered * 100,
                2
            )
            if session.questions_answered > 0
            else None
        )

        return {
            "session_id": session.id,
            "status": session.status,
            "questions_answered": session.questions_answered,
            "correct_answers": session.correct_answers,
            "overall_accuracy": overall_accuracy,
            "topic_performance": summarize(topic_stats),
            "difficulty_performance": summarize(difficulty_stats)
        }