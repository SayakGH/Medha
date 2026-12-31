"""Persistence operations for courses routes."""

from medha.models.course import Course

from .base import BaseRepository


class CourseRepository(BaseRepository):
    def course_by_id(self, course_id, published_only=False):
        query = self.db.query(Course).filter(Course.id == course_id)
        if published_only:
            query = query.filter(Course.is_published.is_(True))
        return query.first()

    def courses(self, published_only=False):
        query = self.db.query(Course)
        if published_only:
            query = query.filter(Course.is_published.is_(True))
        return query.order_by(Course.id).all()
