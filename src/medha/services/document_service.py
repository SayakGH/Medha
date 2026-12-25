from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status
from azure.storage.blob import ContentSettings
from azure.core.exceptions import ResourceNotFoundError

from medha.config.settings import CONTAINER_CLIENT, MAX_FILE_SIZE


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


def save_document(file: UploadFile, subtopic_id: int):

    extension = validate_document(file)

    unique_filename = f"{uuid4().hex}{extension}"

    blob_name = f"{subtopic_id}/{unique_filename}"

    content = file.file.read(MAX_FILE_SIZE + 1)

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds 10 MB"
        )

    blob_client = CONTAINER_CLIENT.get_blob_client(blob_name)

    blob_client.upload_blob(
        content,
        overwrite=False,
        content_settings=ContentSettings(
            content_type=file.content_type
        )
    )

    return blob_name


def get_document(blob_name: str):

    blob_client = CONTAINER_CLIENT.get_blob_client(blob_name)

    try:
        properties = blob_client.get_blob_properties()
        content = blob_client.download_blob().readall()

        content_type = (
            properties.content_settings.content_type
            or "application/octet-stream"
        )

        return content, content_type

    except ResourceNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Document file not found"
        )


def delete_document(blob_name: str):

    blob_client = CONTAINER_CLIENT.get_blob_client(blob_name)

    try:
        blob_client.delete_blob()

    except ResourceNotFoundError:
        pass