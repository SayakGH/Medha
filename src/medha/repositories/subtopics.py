"""Persistence operations for subtopics routes."""

from medha.models.subtopic import Subtopic

from .base import BaseRepository


class SubtopicRepository(BaseRepository):
    def subtopic_by_id(self, subtopic_id):
        return self.db.query(Subtopic).filter(Subtopic.id == subtopic_id).first()

    def subtopic_in_course(self, subtopic_id, course_id):
        return self.db.query(Subtopic).filter(Subtopic.id == subtopic_id, Subtopic.course_id == course_id).first()

    def subtopics_for_course(self, course_id):
        return self.db.query(Subtopic).filter(Subtopic.course_id == course_id).order_by(
            Subtopic.sequence_order, Subtopic.id
        ).all()

    def count_subtopics_in_course(self, course_id, ids):
        return self.db.query(Subtopic).filter(
            Subtopic.course_id == course_id, Subtopic.id.in_(ids)
        ).count()
