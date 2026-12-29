from medha.services.ingestion_service import get_vector_store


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
