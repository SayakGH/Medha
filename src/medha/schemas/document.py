from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentResponse(BaseModel):

    id: int
    subtopic_id: int
    filename: str
    content_type: str
    uploaded_by: int
    uploaded_at: datetime
    status: str 
    chunk_count: int | None = None 
    job_id: str | None = None

    model_config = ConfigDict(
        from_attributes=True
    )