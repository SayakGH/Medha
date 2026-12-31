from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    JSON,
    Boolean,
    UniqueConstraint,
)

from medha.database import Base


def now():
    return datetime.now(timezone.utc)


class PracticeSession(Base):
    __tablename__ = "practice_sessions"

    id = Column(
        String(32),
        primary_key=True,
        default=lambda: uuid4().hex,
    )

    learner_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    course_id = Column(
        Integer,
        ForeignKey("courses.id"),
        nullable=False,
        index=True,
    )

    status = Column(
        String(20),
        nullable=False,
        default="active",
    )

    topic_ids = Column(JSON, nullable=False)

    # Learner-selected number of questions
    question_count = Column(
        Integer,
        nullable=False,
        default=10,
        server_default="10",
    )

    current_difficulty = Column(
        String(10),
        nullable=False,
        default="easy",
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=now,
    )

    finished_at = Column(DateTime(timezone=True))


class PracticeQuestion(Base):
    __tablename__ = "practice_questions"

    __table_args__ = (
        UniqueConstraint("session_id", "position"),
    )

    id = Column(Integer, primary_key=True)

    session_id = Column(
        String(32),
        ForeignKey("practice_sessions.id"),
        nullable=False,
        index=True,
    )

    position = Column(Integer, nullable=False)

    subtopic_id = Column(
        Integer,
        ForeignKey("subtopics.id"),
        nullable=False,
    )

    difficulty = Column(String(10), nullable=False)

    question = Column(String(2000), nullable=False)

    options = Column(JSON, nullable=False)

    correct_option = Column(String(1), nullable=False)

    explanation = Column(
        String(2000),
        nullable=False,
        default="",
    )

    selected_option = Column(String(1))

    is_correct = Column(Boolean)

    answered_at = Column(DateTime(timezone=True))