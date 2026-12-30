from sqlalchemy.orm import sessionmaker

from medha.models.course import Course
from medha.models.document import Document
from medha.models.subtopic import Subtopic
from medha.services.ingestion_service import ingest_document
from medha.services.ingestion_service import get_vector_store


def test_empty_document_fails_ingestion(db_session, admin_user, isolated_upload_dir):
    course = Course(title="Course", created_by=admin_user.id)
    db_session.add(course)
    db_session.flush()
    subtopic = Subtopic(course_id=course.id, title="Topic", sequence_order=1)
    db_session.add(subtopic)
    db_session.flush()

    file_path = isolated_upload_dir / str(subtopic.id) / "empty.txt"
    file_path.parent.mkdir(parents=True)
    file_path.write_bytes(b"")
    document = Document(
        subtopic_id=subtopic.id,
        filename="empty.txt",
        storage_path=f"{subtopic.id}/empty.txt",
        content_type="text/plain",
        uploaded_by=admin_user.id,
    )
    db_session.add(document)
    db_session.commit()

    ingest_document(document.id, sessionmaker(bind=db_session.bind))
    db_session.refresh(document)
    assert document.ingestion_status == "failed"
    assert document.ingestion_error == "Document contains no extractable text"


def test_upload_triggers_chroma_ingestion_and_delete_cleans_vectors(
    client,
    admin_headers,
    subtopic,
):
    sub_id = subtopic["id"]

    upload_resp = client.post(
        f"/subtopics/{sub_id}/documents",
        files={
            "file": (
                "rag_notes.txt",
                b"Retrieval-Augmented Generation combines ChromaDB with LangGraph.",
                "text/plain",
            )
        },
        headers=admin_headers,
    )
    assert upload_resp.status_code == 201
    doc_id = upload_resp.json()["id"]

    listed = client.get(f"/subtopics/{sub_id}/documents", headers=admin_headers)
    assert listed.status_code == 200
    assert listed.json()[0]["ingestion_status"] == "completed"

    vector_store = get_vector_store()
    stored = vector_store.get(where={"document_id": doc_id})
    assert len(stored["ids"]) >= 1
    assert stored["metadatas"][0]["course_id"] == subtopic["course_id"]
    assert stored["metadatas"][0]["subtopic_id"] == sub_id

    del_resp = client.delete(f"/documents/{doc_id}", headers=admin_headers)
    assert del_resp.status_code == 204

    after_delete = vector_store.get(where={"document_id": doc_id})
    assert len(after_delete["ids"]) == 0
