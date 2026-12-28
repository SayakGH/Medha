from medha.database import SessionLocal
from medha.models.subtopic import Subtopic
from medha_mcp.schemas.course import SubtopicResponse


def get_course_subtopics(course_id: int) -> list[SubtopicResponse]:
    """
    Retrieve all learning subtopics belonging to a specific MEDHA course.

    Use this tool when a learner asks about the structure, syllabus,
    available subtopics, or learning sequence of their selected course.

    Args:
        course_id (int):
            The unique ID of the course selected by the learner.
            This ID should come from the application's course context.
            Do not ask the learner to manually provide the course ID.

    Returns:
        list[SubtopicResponse]:
            A list of subtopics belonging to the specified course,
            ordered by their sequence_order.

            Each subtopic contains:
            - id: Unique identifier of the subtopic.
            - title: Name of the subtopic.
            - description: Description of the learning content.
            - sequence_order: Position of the subtopic in the course.

            Returns an empty list if no subtopics are found.

    """

    with SessionLocal() as db:
        subtopics = (
            db.query(Subtopic)
            .filter(Subtopic.course_id == course_id)
            .order_by(Subtopic.sequence_order)
            .all()
        )

        return [
            SubtopicResponse.model_validate(topic)
            for topic in subtopics
        ]