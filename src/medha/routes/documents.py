
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status
)

from sqlalchemy.orm import Session, sessionmaker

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
    delete_document as delete_local_document
)
from medha.services.ingestion_service import (
    delete_document_vectors,
    ingest_document
)

from urllib.parse import quote


router = APIRouter()

@router.post(
    "/subtopics/{subtopic_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED
)
def upload_document(
    subtopic_id: int,
    background_tasks: BackgroundTasks,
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
        delete_local_document(storage_path)
        raise

    session_factory = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=db.get_bind(),
    )
    background_tasks.add_task(ingest_document, document.id, session_factory)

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

    document = db.query(Document).filter(
        Document.id == document_id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    ensure_course_editable(document.subtopic.course)

    storage_path = document.storage_path

    delete_document_vectors(document.id)
    delete_local_document(storage_path)

    db.delete(document)

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise