from sqlalchemy import (
    Column,
    ForeignKey,
    Integer,
    String,
    Text
)

from sqlalchemy.orm import relationship

from medha.database import Base


class Subtopic(Base):

    __tablename__ = "subtopics"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    course_id = Column(
        Integer,
        ForeignKey("courses.id"),
        nullable=False,
        index=True
    )

    title = Column(
        String(200),
        nullable=False
    )

    description = Column(
        Text,
        nullable=True
    )

    sequence_order = Column(
        Integer,
        nullable=False
    )

    course = relationship(
        "Course",
        back_populates="subtopics"
    )

    documents = relationship(
        "Document",
        back_populates="subtopic"
    )

    questions = relationship(
    "InitialQuizQuestion",
    back_populates="subtopic"
    )