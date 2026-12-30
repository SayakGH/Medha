from medha.models.course import Course
from medha.models.document import Document
from medha.models.initial_quiz import InitialQuizQuestion
from medha.models.subtopic import Subtopic
from medha.services.publishing import validate_course_for_publishing


def test_all_documents_must_finish_ingestion_before_publishing(db_session, admin_user):
    course = Course(title="Ready course", created_by=admin_user.id)
    db_session.add(course)
    db_session.flush()

    subtopic = Subtopic(course_id=course.id, title="Topic", sequence_order=1)
    db_session.add(subtopic)
    db_session.flush()

    db_session.add(
        InitialQuizQuestion(
            subtopic_id=subtopic.id,
            question="Which answer is correct?",
            option_a="First",
            option_b="Second",
            option_c="Third",
            option_d="Fourth",
            correct_option="A",
        )
    )
    document = Document(
        subtopic_id=subtopic.id,
        filename="notes.txt",
        storage_path=f"{subtopic.id}/notes.txt",
        content_type="text/plain",
        uploaded_by=admin_user.id,
    )
    db_session.add(document)
    db_session.commit()

    for ingestion_status in ("pending", "processing", "failed"):
        document.ingestion_status = ingestion_status
        db_session.commit()
        result = validate_course_for_publishing(db_session, course)
        assert result.can_publish is False
        assert result.subtopics[0].issues == [
            f"Document {document.id} is not ready (ingestion status: {ingestion_status})"
        ]

    document.ingestion_status = "completed"
    db_session.commit()
    assert validate_course_for_publishing(db_session, course).can_publish is True
