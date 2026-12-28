from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String
)

from sqlalchemy.orm import relationship

from medha.database import Base


class Document(Base):

    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)

    subtopic_id = Column(
        Integer,
        ForeignKey("subtopics.id"),
        nullable=False,
        index=True
    )

    filename = Column(String(255), nullable=False)

    storage_path = Column(String(500), nullable=False)

    content_type = Column(String(100), nullable=False)

    status = Column(String(20), nullable=False, default="queued") 

    ingestion_error = Column(String(1000), nullable=True) 

    chunk_count = Column(Integer, nullable=True) 
    
    job_id = Column(String(100), nullable=True)

    uploaded_by = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False
    )

    uploaded_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    subtopic = relationship(
        "Subtopic",
        back_populates="documents"
    )