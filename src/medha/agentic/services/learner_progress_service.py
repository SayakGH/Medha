from collections import defaultdict

from sqlalchemy import select

from ...db.database import SessionLocal
from ...db.models import (
    QuizAttempt,
    AdaptiveQuizSession,
    AdaptiveQuizQuestion,
    AdaptiveQuizAnswer,
)

from ..tools.analytics_tools import classify_revision_status


def get_learner_progress(
    learner_id: str,
    course_id: str
) -> dict:
    """
    Combine initial assessments and adaptive practice
    into a comprehensive learner progress report.
    """

    with SessionLocal() as db:

        # ------------------------------------
        # INITIAL ASSESSMENT RESULTS
        # ------------------------------------

        initial_attempts = db.scalars(
            select(QuizAttempt).where(
                QuizAttempt.learner_id == learner_id,
                QuizAttempt.course_id == course_id
            )
        ).all()

        initial_stats = defaultdict(
            lambda: {"correct": 0, "questions": 0}
        )

        for attempt in initial_attempts:
            initial_stats[attempt.topic]["correct"] += attempt.correct
            initial_stats[attempt.topic]["questions"] += attempt.questions

        # ------------------------------------
        # ADAPTIVE PRACTICE RESULTS
        # ------------------------------------

        adaptive_records = db.execute(
            select(
                AdaptiveQuizQuestion.topic,
                AdaptiveQuizAnswer.is_correct
            )
            .join(
                AdaptiveQuizAnswer,
                AdaptiveQuizAnswer.question_id == AdaptiveQuizQuestion.id
            )
            .join(
                AdaptiveQuizSession,
                AdaptiveQuizSession.id == AdaptiveQuizQuestion.session_id
            )
            .where(
                AdaptiveQuizSession.learner_id == learner_id,
                AdaptiveQuizSession.course_id == course_id
            )
        ).all()

        adaptive_stats = defaultdict(
            lambda: {"correct": 0, "questions": 0}
        )

        for topic, is_correct in adaptive_records:
            adaptive_stats[topic]["questions"] += 1

            if is_correct:
                adaptive_stats[topic]["correct"] += 1

        # ------------------------------------
        # COMBINED TOPIC REPORT
        # ------------------------------------

        all_topics = set(initial_stats) | set(adaptive_stats)

        topic_progress = []

        for topic in sorted(all_topics):

            initial = initial_stats[topic]
            adaptive = adaptive_stats[topic]

            initial_accuracy = (
                round(
                    initial["correct"] / initial["questions"] * 100,
                    2
                )
                if initial["questions"] else None
            )

            adaptive_accuracy = (
                round(
                    adaptive["correct"] / adaptive["questions"] * 100,
                    2
                )
                if adaptive["questions"] else None
            )

            total_correct = (
                initial["correct"] + adaptive["correct"]
            )

            total_questions = (
                initial["questions"] + adaptive["questions"]
            )

            combined_accuracy = round(
                total_correct / total_questions * 100,
                2
            )

            status = classify_revision_status(
                combined_accuracy
            )

            topic_progress.append({
                "topic": topic,
                "initial_accuracy": initial_accuracy,
                "adaptive_accuracy": adaptive_accuracy,
                "combined_accuracy": combined_accuracy,
                "status": status,
                "total_questions": total_questions
            })

        # ------------------------------------
        # REVISION PRIORITIES
        # ------------------------------------

        weak_topics = [
            item["topic"]
            for item in topic_progress
            if item["status"] == "Review Needed"
        ]

        return {
            "learner_id": learner_id,
            "course_id": course_id,
            "topic_progress": topic_progress,
            "weak_topics": weak_topics,
            "topics_assessed": len(topic_progress)
        }