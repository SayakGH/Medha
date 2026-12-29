from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text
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

    ingestion_status = Column(
        String(20),
        default="pending",
        nullable=False
    )

    ingestion_error = Column(
        Text,
        nullable=True
    )

    subtopic = relationship(
        "Subtopic",
        back_populates="documents"
    )