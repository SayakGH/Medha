def test_upload_valid_documents_and_duplicate_names(client, admin_headers, subtopic, sample_pdf_bytes):
    sub_id = subtopic["id"]

    pdf_resp = client.post(
        f"/subtopics/{sub_id}/documents",
        files={"file": ("notes.pdf", sample_pdf_bytes, "application/pdf")},
        headers=admin_headers,
    )
    assert pdf_resp.status_code == 201
    pdf_data = pdf_resp.json()
    assert "storage_path" not in pdf_data

    dup_resp = client.post(
        f"/subtopics/{sub_id}/documents",
        files={"file": ("notes.pdf", sample_pdf_bytes, "application/pdf")},
        headers=admin_headers,
    )
    assert dup_resp.status_code == 201
    assert dup_resp.json()["id"] != pdf_data["id"]

    txt_resp = client.post(
        f"/subtopics/{sub_id}/documents",
        files={"file": ("readme.txt", b"Plain text study material", "text/plain")},
        headers=admin_headers,
    )
    assert txt_resp.status_code == 201


def test_upload_invalid_extension_or_oversized_or_forbidden(client, admin_headers, learner_a_headers, subtopic, sample_pdf_bytes):
    sub_id = subtopic["id"]

    exe_resp = client.post(
        f"/subtopics/{sub_id}/documents",
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
        headers=admin_headers,
    )
    assert exe_resp.status_code == 400

    oversized = b"%PDF-1.4\n" + (b"a" * (10 * 1024 * 1024 + 10))
    big_resp = client.post(
        f"/subtopics/{sub_id}/documents",
        files={"file": ("huge.pdf", oversized, "application/pdf")},
        headers=admin_headers,
    )
    assert big_resp.status_code == 413

    assert (
        client.post(
            "/subtopics/999999/documents",
            files={"file": ("notes.pdf", sample_pdf_bytes, "application/pdf")},
            headers=admin_headers,
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/subtopics/{sub_id}/documents",
            files={"file": ("notes.pdf", sample_pdf_bytes, "application/pdf")},
            headers=learner_a_headers,
        ).status_code
        == 403
    )


def test_list_download_and_delete_document(client, admin_headers, learner_a_headers, subtopic, sample_pdf_bytes):
    sub_id = subtopic["id"]

    assert client.get(f"/subtopics/{sub_id}/documents", headers=admin_headers).json() == []

    upload = client.post(
        f"/subtopics/{sub_id}/documents",
        files={"file": ("guide.pdf", sample_pdf_bytes, "application/pdf")},
        headers=admin_headers,
    )
    doc_id = upload.json()["id"]

    listed = client.get(f"/subtopics/{sub_id}/documents", headers=admin_headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    assert client.get(f"/subtopics/{sub_id}/documents", headers=learner_a_headers).status_code == 404
    assert client.get("/subtopics/999999/documents", headers=admin_headers).status_code == 404

    download = client.get(f"/documents/{doc_id}/download", headers=admin_headers)
    assert download.status_code == 200
    assert download.content == sample_pdf_bytes

    assert client.get(f"/documents/{doc_id}/download", headers=learner_a_headers).status_code == 404
    assert client.get("/documents/999999/download", headers=admin_headers).status_code == 404

    assert client.delete(f"/documents/{doc_id}", headers=learner_a_headers).status_code == 403
    assert client.delete(f"/documents/{doc_id}", headers=admin_headers).status_code == 204
    assert client.delete(f"/documents/{doc_id}", headers=admin_headers).status_code == 404


def test_upload_logs_exception_when_enqueue_fails(
    client, admin_headers, subtopic, sample_pdf_bytes, monkeypatch, caplog
):
    class FailingQueue:
        def enqueue(self, *args, **kwargs):
            raise ConnectionError("Redis connection refused")

    monkeypatch.setattr("medha.routes.documents.get_document_queue", lambda: FailingQueue())

    with caplog.at_level("ERROR", logger="medha.routes.documents"):
        resp = client.post(
            f"/subtopics/{subtopic['id']}/documents",
            files={"file": ("notes.pdf", sample_pdf_bytes, "application/pdf")},
            headers=admin_headers,
        )

    assert resp.status_code == 503
    assert resp.json()["detail"] == "Ingestion queue unavailable"
    assert "Failed to enqueue ingestion job" in caplog.text
    assert "Redis connection refused" in caplog.text
