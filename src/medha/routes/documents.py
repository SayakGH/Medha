
from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status
)

from sqlalchemy.orm import Session

from medha.database import get_db

from medha.middlewares.dependencies import (
    get_current_user,
    require_admin
)

from medha.models import User
from medha.models.document import Document
from medha.models.subtopic import Subtopic

from medha.schemas.document import DocumentResponse

from fastapi.responses import Response

from medha.services.course_lock import ensure_course_editable
from medha.services.document_service import (
    save_document,
    get_document,
    delete_document as delete_blob_document
)

import logging
from urllib.parse import quote

logger = logging.getLogger(__name__)

from rq import Retry 
from medha.database.redis_client import get_document_queue 
from medha.workers.tasks import process_document 
from medha.services.vector_service import delete_document_vectors


router = APIRouter()

@router.post(
    "/subtopics/{subtopic_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED
)
def upload_document(
    subtopic_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    subtopic = db.query(Subtopic).filter(
        Subtopic.id == subtopic_id
    ).first()

    if subtopic is None:
        raise HTTPException(
            status_code=404,
            detail="Subtopic not found"
        )

    ensure_course_editable(subtopic.course)

    storage_path = save_document(
        file,
        subtopic_id
    )

    document = Document(
        subtopic_id=subtopic_id,
        filename=file.filename,
        storage_path=storage_path,
        content_type=file.content_type,
        uploaded_by=admin.id
    )

    db.add(document)

    try:
        db.commit()
        db.refresh(document)

    except Exception:
        db.rollback()
        delete_blob_document(storage_path)
        raise

    try: 
        job = get_document_queue().enqueue( 
            process_document, 
            document.id, 
            job_timeout=1800, 
            retry=Retry(max=3, interval=[30, 60, 120]), 
        ) 
        document.job_id = job.id 
        document.status = "queued" 
        db.commit() 
        db.refresh(document) 
    except Exception: 
        logger.exception("Failed to enqueue ingestion job for document %s", document.id)
        db.rollback() 
        document.status = "failed" 
        document.ingestion_error = "Unable to enqueue ingestion job" 
        db.add(document) 
        db.commit() 
        raise HTTPException(status_code=503, detail="Ingestion queue unavailable") 
    return document 

@router.get(
    "/subtopics/{subtopic_id}/documents",
    response_model=list[DocumentResponse]
)
def get_documents(
    subtopic_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    subtopic = db.query(Subtopic).filter(
        Subtopic.id == subtopic_id
    ).first()

    if subtopic is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subtopic not found"
        )

    if (
        current_user.role != "admin"
        and not subtopic.course.is_published
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subtopic not found"
        )

    return db.query(Document).filter(
        Document.subtopic_id == subtopic_id
    ).all()

@router.get(
    "/documents/{document_id}/download"
)
def download_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    document = db.query(Document).filter(
        Document.id == document_id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    if (
        current_user.role != "admin"
        and not document.subtopic.course.is_published
    ):
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    content, content_type = get_document(
        document.storage_path
    )

    return Response(
        content=content,
        media_type=content_type,
        headers={
            "Content-Disposition": (
                f"inline; filename*=UTF-8''"
                f"{quote(document.filename, safe='')}"
            ),
            "X-Content-Type-Options": "nosniff"
        }
    )

@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    document = db.get(Document, document_id) 
    if document is None: 
        raise HTTPException(status_code=404, detail="Document not found") 
    ensure_course_editable(document.subtopic.course) 
    if document.status in {"queued", "processing"}: 
        raise HTTPException( 
            status_code=409, 
            detail="Ingestion active; finish or cancel before deletion", 
        ) 
    course_id = document.subtopic.course_id 
    # Must not remove SQL record if vector cleanup fails. 
    delete_document_vectors(course_id, document.id) 
    delete_blob_document(document.storage_path) 
    db.delete(document) 
    db.commit() 

    @router.get("/documents/{document_id}/status") 
    def ingestion_status( 
        document_id: int, 
        db: Session = Depends(get_db), 
        current_user: User = Depends(get_current_user), 
    ): 
        doc = db.get(Document, document_id) 
        if doc is None or ( 
            current_user.role != "admin" 
            and not doc.subtopic.course.is_published 
        ): 
            raise HTTPException(status_code=404, detail="Document not found") 
        return { 
            "document_id": doc.id, 
            "status": doc.status, 
            "chunk_count": doc.chunk_count, 
            "job_id": doc.job_id, 
            "error": doc.ingestion_error if current_user.role == "admin" else None, 
        } 