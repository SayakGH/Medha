from pathlib import Path

from sqlalchemy.orm import Session

from langchain_community.document_loaders import (
    PyPDFLoader,
    Docx2txtLoader,
    TextLoader,
)

from medha.models.course import Course
from medha.models.subtopic import Subtopic
from medha.models.document import Document

from medha.services.document_service import _resolve_storage_path


def get_approved_content(
    db: Session,
    course_id: int,
    subtopic_id: int,
) -> list[dict]:
    """
    Retrieve learning content for a published MEDHA course.

    This function:
    - Validates the published course.
    - Validates the selected subtopic.
    - Reads successfully ingested documents.
    - Extracts text directly from stored files.
    - Returns content with source identifiers.

    It does not invoke the RAG workflow.
    """

    course = db.get(Course, course_id)

    if course is None or not course.is_published:
        raise ValueError("Published course not found")

    subtopic = db.get(Subtopic, subtopic_id)

    if subtopic is None or subtopic.course_id != course_id:
        raise ValueError("Subtopic does not belong to this course")

    documents = (
        db.query(Document)
        .filter(
            Document.subtopic_id == subtopic_id,
            Document.ingestion_status == "completed",
        )
        .order_by(Document.id)
        .all()
    )

    sections = []

    for document in documents:

        file_path = _resolve_storage_path(
            document.storage_path
        )

        if not file_path.is_file():
            continue

        extension = file_path.suffix.lower()

        if extension == ".pdf":
            loader = PyPDFLoader(str(file_path))

        elif extension == ".docx":
            loader = Docx2txtLoader(str(file_path))

        elif extension == ".txt":
            loader = TextLoader(
                str(file_path),
                encoding="utf-8"
            )

        else:
            continue

        try:
            extracted_documents = loader.load()

        except Exception:
            # An unreadable document should not stop
            # other approved documents from being used.
            continue

        for index, extracted in enumerate(extracted_documents):

            content = extracted.page_content.strip()

            if not content:
                continue

            sections.append({
                "section_id": f"DOC-{document.id}-{index}",
                "course_id": course_id,
                "subtopic_id": subtopic_id,
                "topic": subtopic.title,
                "document_id": document.id,
                "filename": document.filename,
                "content": content,
            })

    return sections