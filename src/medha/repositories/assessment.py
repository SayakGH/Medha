"""Persistence operations for assessment routes."""

from sqlalchemy.orm import selectinload
from medha.models.assessment import InitialQuizAnswer, InitialQuizAttempt

from .base import BaseRepository


class AssessmentRepository(BaseRepository):
    def assessment_attempt(self, learner_id, course_id):
        return self.db.query(InitialQuizAttempt).options(
            selectinload(InitialQuizAttempt.answers)
        ).filter(
            InitialQuizAttempt.learner_id == learner_id,
            InitialQuizAttempt.course_id == course_id,
        ).first()

    def create_assessment_attempt(self, attempt, questions):
        self.db.add(attempt)
        self.db.flush()
        for question in questions:
            snapshot = {
                "question": question.question,
                "option_a": question.option_a,
                "option_b": question.option_b,
                "option_c": question.option_c,
                "option_d": question.option_d,
                "correct_option": question.correct_option,
                "explanation": question.explanation,
                "difficulty": question.difficulty,
                "subtopic_title": question.subtopic.title,
            }
            self.db.add(InitialQuizAnswer(
                attempt_id=attempt.id, question_id=question.id,
                subtopic_id=question.subtopic_id, question_snapshot=snapshot,
            ))
        self.db.commit()
