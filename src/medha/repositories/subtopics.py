"""Persistence operations for subtopics routes."""

from pydantic import TypeAdapter

from medha.models.subtopic import Subtopic
from medha.schemas.subtopic import SubtopicResponse

from .base import BaseRepository


class SubtopicRepository(BaseRepository):

    CACHE_TTL = 600

    @staticmethod
    def _cache_namespace(course_id):

        return f"subtopics:{course_id}"

    def subtopic_by_id(self, subtopic_id):

        return self.db.query(Subtopic).filter(
            Subtopic.id == subtopic_id
        ).first()

    def subtopic_in_course(
        self,
        subtopic_id,
        course_id
    ):

        return self.db.query(Subtopic).filter(
            Subtopic.id == subtopic_id,
            Subtopic.course_id == course_id
        ).first()

    def subtopics_for_course(self, course_id):

        return self.db.query(Subtopic).filter(
            Subtopic.course_id == course_id
        ).order_by(
            Subtopic.sequence_order,
            Subtopic.id
        ).all()

    def count_subtopics_in_course(
        self,
        course_id,
        ids
    ):

        return self.db.query(Subtopic).filter(
            Subtopic.course_id == course_id,
            Subtopic.id.in_(ids)
        ).count()

    def cached_subtopics_for_course(self, course_id):

        adapter = TypeAdapter(list[SubtopicResponse])

        def loader():

            subtopics = self.subtopics_for_course(
                course_id
            )

            validated = adapter.validate_python(
                subtopics,
                from_attributes=True
            )

            return adapter.dump_python(
                validated,
                mode="json"
            )

        result = self.cache.get_or_load(
            namespace=self._cache_namespace(course_id),
            key="list",
            loader=loader,
            ttl=self.CACHE_TTL
        )

        return adapter.validate_python(result)

    def save(self, entity):

        result = super().save(entity)

        self.cache.invalidate(
            self._cache_namespace(entity.course_id)
        )

        return result

    def save_many(self, entities):

        entities = list(entities)

        course_ids = {
            entity.course_id
            for entity in entities
        }

        result = super().save_many(entities)

        for course_id in course_ids:

            self.cache.invalidate(
                self._cache_namespace(course_id)
            )

        return result

    def commit_changes(self, entity=None):

        result = super().commit_changes(entity)

        if entity is not None:

            self.cache.invalidate(
                self._cache_namespace(entity.course_id)
            )

        else:

            # Safe fallback when the affected course is unknown
            self.cache.clear()

        return result

    def delete(self, entity):

        course_id = entity.course_id

        super().delete(entity)

        self.cache.invalidate(
            self._cache_namespace(course_id)
        )