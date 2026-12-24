from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status
)

from fastapi.responses import FileResponse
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

from medha.services.document_service import save_document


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
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subtopic not found"
        )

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
        Path(storage_path).unlink(missing_ok=True)
        raise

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
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )

    if (
        current_user.role != "admin"
        and not document.subtopic.course.is_published
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )

    file_path = Path(document.storage_path)

    if not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document file not found"
        )

    return FileResponse(
        path=file_path,
        filename=document.filename,
        media_type=document.content_type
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
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )

    file_path = Path(document.storage_path)

    db.delete(document)
    db.commit()

    file_path.unlink(missing_ok=True)