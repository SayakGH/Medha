from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile

from medha.config import settings


ALLOWED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".txt"
}

ALLOWED_CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain"
}


def _resolve_storage_path(storage_path: str) -> Path:
    """Resolve a relative storage path inside UPLOAD_DIR, preventing path traversal."""
    base_dir = Path(settings.UPLOAD_DIR).resolve()
    file_path = (base_dir / storage_path).resolve()
    if not file_path.is_relative_to(base_dir):
        raise HTTPException(
            status_code=400,
            detail="Invalid document storage path"
        )
    return file_path


def validate_document(file: UploadFile):

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is required"
        )

    extension = Path(file.filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, DOCX and TXT files are allowed"
        )

    if file.content_type != ALLOWED_CONTENT_TYPES[extension]:
        raise HTTPException(
            status_code=400,
            detail="Invalid document content type"
        )

    return extension


def save_document(file: UploadFile, subtopic_id: int) -> str:

    extension = validate_document(file)

    content = file.file.read(settings.MAX_FILE_SIZE + 1)

    if len(content) > settings.MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds 10 MB"
        )

    unique_filename = f"{uuid4().hex}{extension}"
    relative_path = f"{subtopic_id}/{unique_filename}"
    file_path = _resolve_storage_path(relative_path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_bytes(content)

    return relative_path


def get_document(storage_path: str) -> tuple[bytes, str]:

    file_path = _resolve_storage_path(storage_path)

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Document file not found"
        )

    content = file_path.read_bytes()
    content_type = ALLOWED_CONTENT_TYPES.get(
        file_path.suffix.lower(),
        "application/octet-stream"
    )

    return content, content_type


def delete_document(storage_path: str) -> None:

    file_path = _resolve_storage_path(storage_path)
    file_path.unlink(missing_ok=True)