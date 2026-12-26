from sqlalchemy import (
    Column,
    ForeignKey,
    Integer,
    String,
    Text
)

from sqlalchemy.orm import relationship

from medha.database import Base


class InitialQuizQuestion(Base):

    __tablename__ = "initial_quiz_questions"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    subtopic_id = Column(
        Integer,
        ForeignKey("subtopics.id"),
        nullable=False,
        index=True
    )

    question = Column(
        Text,
        nullable=False
    )

    option_a = Column(String(500), nullable=False)
    option_b = Column(String(500), nullable=False)
    option_c = Column(String(500), nullable=False)
    option_d = Column(String(500), nullable=False)

    correct_option = Column(
        String(1),
        nullable=False
    )

    explanation = Column(
        Text,
        nullable=True
    )

    difficulty = Column(
        String(20),
        default="easy",
        nullable=False
    )

    subtopic = relationship(
        "Subtopic",
        back_populates="questions"
    )