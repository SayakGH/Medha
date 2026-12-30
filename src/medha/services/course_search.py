"""Course-scoped retrieval with SQL validation of every indexed source."""

from sqlalchemy.orm import Session

from medha.models.document import Document
from medha.models.subtopic import Subtopic
from medha.services.ingestion_service import get_vector_store
from medha.workflow.rag_workflow.hybrid_retrieval import hybrid_search


def search_course_notes(
    db: Session,
    course_id: int,
    query: str,
    subtopic_id: int | None = None,
    limit: int = 4,
) -> list[dict]:
    terms = query.strip()
    if not terms or len(terms) > 500:
        raise ValueError("Query must be between 1 and 500 characters")
    if not 1 <= limit <= 5:
        raise ValueError("Limit must be between 1 and 5")

    approved = (
        db.query(Document)
        .join(Subtopic, Document.subtopic_id == Subtopic.id)
        .filter(
            Subtopic.course_id == course_id,
            Document.ingestion_status == "completed",
        )
    )
    if subtopic_id is not None:
        approved = approved.filter(Document.subtopic_id == subtopic_id)
    documents = {document.id: document for document in approved.all()}
    if not documents:
        return []

    metadata_filter = {"course_id": course_id}
    if subtopic_id is not None:
        metadata_filter = {
            "$and": [
                {"course_id": course_id},
                {"subtopic_id": subtopic_id},
            ]
        }

    candidates = hybrid_search(
        get_vector_store(), terms, metadata_filter, k=max(limit * 3, 12)
    )
    hits = []
    for candidate in candidates:
        metadata = candidate.metadata or {}
        try:
            document_id = int(metadata.get("document_id"))
        except (TypeError, ValueError):
            continue
        document = documents.get(document_id)
        if document is None:
            continue
        excerpt = candidate.page_content.strip()[:1000]
        if not excerpt:
            continue
        hits.append({
            "document_id": document.id,
            "subtopic_id": document.subtopic_id,
            "filename": document.filename,
            "excerpt": excerpt,
            "chunk_id": str(candidate.id or ""),
        })
        if len(hits) == limit:
            break
    return hits
