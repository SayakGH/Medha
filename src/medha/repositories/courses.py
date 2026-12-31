"""Persistence operations for courses routes."""

from pydantic import TypeAdapter

from medha.models.course import Course
from medha.schemas.course import CourseResponse

from .base import BaseRepository


class CourseRepository(BaseRepository):

    CACHE_NAMESPACE = "courses"
    CACHE_TTL = 600

    def course_by_id(
        self,
        course_id,
        published_only=False
    ):

        query = self.db.query(Course).filter(
            Course.id == course_id
        )

        if published_only:

            query = query.filter(
                Course.is_published.is_(True)
            )

        return query.first()

    def courses(self, published_only=False):

        query = self.db.query(Course)

        if published_only:

            query = query.filter(
                Course.is_published.is_(True)
            )

        return query.order_by(Course.id).all()

    def cached_courses(self, published_only=False):

        adapter = TypeAdapter(list[CourseResponse])

        def loader():

            courses = self.courses(
                published_only=published_only
            )

            validated = adapter.validate_python(
                courses,
                from_attributes=True
            )

            return adapter.dump_python(
                validated,
                mode="json"
            )

        result = self.cache.get_or_load(
            namespace=self.CACHE_NAMESPACE,
            key=f"list:{published_only}",
            loader=loader,
            ttl=self.CACHE_TTL
        )

        return adapter.validate_python(result)

    def save(self, entity):

        result = super().save(entity)

        self.cache.invalidate(
            self.CACHE_NAMESPACE
        )

        return result

    def save_many(self, entities):

        result = super().save_many(entities)

        self.cache.invalidate(
            self.CACHE_NAMESPACE
        )

        return result

    def commit_changes(self, entity=None):

        result = super().commit_changes(entity)

        self.cache.invalidate(
            self.CACHE_NAMESPACE
        )

        return result

    def delete(self, entity):

        super().delete(entity)

        self.cache.invalidate(
            self.CACHE_NAMESPACE
        )