from sqlalchemy.orm import Session, selectinload

from medha.models.course import Course
from medha.models.subtopic import Subtopic

from medha.schemas.publishing import (
    CoursePublishingStatus,
    SubtopicPublishingStatus
)


VALID_OPTIONS = {"A", "B", "C", "D"}


def validate_course_for_publishing(
    db: Session,
    course: Course
) -> CoursePublishingStatus:

    subtopics = (
        db.query(Subtopic)
        .options(
            selectinload(Subtopic.documents),
            selectinload(Subtopic.questions)
        )
        .filter(Subtopic.course_id == course.id)
        .order_by(
            Subtopic.sequence_order,
            Subtopic.id
        )
        .all()
    )

    course_issues = []
    subtopic_statuses = []

    total_documents = 0
    total_questions = 0

    if not subtopics:
        course_issues.append(
            "Course must contain at least one subtopic"
        )

    for subtopic in subtopics:

        issues = []

        document_count = len(subtopic.documents)
        question_count = len(subtopic.questions)

        total_documents += document_count
        total_questions += question_count

        if document_count == 0:
            issues.append(
                "At least one document is required"
            )
        else:
            for document in subtopic.documents:
                if document.ingestion_status != "completed":
                    issues.append(
                        f"Document {document.id} is not ready "
                        f"(ingestion status: {document.ingestion_status})"
                    )

        if question_count == 0:
            issues.append(
                "At least one quiz question is required"
            )

        for question in subtopic.questions:

            if not question.question or not question.question.strip():
                issues.append(
                    f"Question {question.id} has empty question text"
                )

            options = [
                question.option_a,
                question.option_b,
                question.option_c,
                question.option_d
            ]

            if any(
                not option or not option.strip()
                for option in options
            ):
                issues.append(
                    f"Question {question.id} has empty options"
                )

            if question.correct_option not in VALID_OPTIONS:
                issues.append(
                    f"Question {question.id} has invalid correct answer"
                )

        subtopic_statuses.append(
            SubtopicPublishingStatus(
                subtopic_id=subtopic.id,
                title=subtopic.title,
                document_count=document_count,
                question_count=question_count,
                is_ready=len(issues) == 0,
                issues=issues
            )
        )

    can_publish = (
        len(course_issues) == 0
        and all(
            subtopic.is_ready
            for subtopic in subtopic_statuses
        )
    )

    return CoursePublishingStatus(
        course_id=course.id,
        course_title=course.title,
        is_published=course.is_published,
        can_publish=can_publish,
        total_subtopics=len(subtopics),
        total_documents=total_documents,
        total_questions=total_questions,
        subtopics=subtopic_statuses,
        issues=course_issues
    )
