"""Persistence operations for initial quiz routes."""

from medha.models.initial_quiz import InitialQuizQuestion
from medha.models.subtopic import Subtopic

from .base import BaseRepository


class InitialQuizRepository(BaseRepository):
    def question_by_id(self, question_id):
        return self.db.query(InitialQuizQuestion).filter(InitialQuizQuestion.id == question_id).first()

    def questions_for_subtopic(self, subtopic_id):
        return self.db.query(InitialQuizQuestion).filter(
            InitialQuizQuestion.subtopic_id == subtopic_id
        ).order_by(InitialQuizQuestion.id).all()

    def questions_for_course(self, course_id):
        return self.db.query(InitialQuizQuestion).join(
            Subtopic, InitialQuizQuestion.subtopic_id == Subtopic.id
        ).filter(Subtopic.course_id == course_id).order_by(
            Subtopic.sequence_order, InitialQuizQuestion.id
        ).all()
