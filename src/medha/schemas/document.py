from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentResponse(BaseModel):

    id: int
    subtopic_id: int
    filename: str
    content_type: str
    uploaded_by: int
    uploaded_at: datetime
    ingestion_status: str
    ingestion_error: str | None = None

    model_config = ConfigDict(
        from_attributes=True
    )