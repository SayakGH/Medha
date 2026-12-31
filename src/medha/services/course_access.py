"""Read access rules shared by MEDHA integrations."""

from sqlalchemy.orm import Session

from medha.models.course import Course
from medha.models.subtopic import Subtopic
from medha.models.user import User


class CourseNotFound(LookupError):
    pass


class SubtopicNotFound(LookupError):
    pass


def visible_courses(db: Session, user: User) -> list[Course]:
    query = db.query(Course)
    if user.role != "admin":
        query = query.filter(Course.is_published.is_(True))
    return query.order_by(Course.id).all()


def accessible_course(db: Session, user: User, course_id: int) -> Course:
    course = db.get(Course, course_id)
    if course is None or (user.role != "admin" and not course.is_published):
        raise CourseNotFound("Course not found")
    return course


def subtopic_in_course(db: Session, course_id: int, subtopic_id: int) -> Subtopic:
    subtopic = db.query(Subtopic).filter(
        Subtopic.id == subtopic_id,
        Subtopic.course_id == course_id,
    ).first()
    if subtopic is None:
        raise SubtopicNotFound("Subtopic not found")
    return subtopic
