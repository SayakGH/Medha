from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    Boolean,
    JSON,
)

from sqlalchemy.orm import relationship

from medha.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class InitialQuizAttempt(Base):

    __tablename__ = "initial_quiz_attempts"

    __table_args__ = (
        UniqueConstraint(
            "learner_id",
            "course_id",
            name="uq_initial_attempt_learner_course"
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    learner_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    course_id = Column(
        Integer,
        ForeignKey("courses.id"),
        nullable=False,
        index=True
    )

    status = Column(
        String(20),
        default="in_progress",
        nullable=False
    )

    started_at = Column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    submitted_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    answers = relationship(
        "InitialQuizAnswer",
        back_populates="attempt",
        order_by="InitialQuizAnswer.id"
    )


class InitialQuizAnswer(Base):

    __tablename__ = "initial_quiz_answers"

    __table_args__ = (
        UniqueConstraint(
            "attempt_id",
            "question_id",
            name="uq_attempt_question"
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    attempt_id = Column(
        Integer,
        ForeignKey("initial_quiz_attempts.id"),
        nullable=False,
        index=True
    )

    question_id = Column(
        Integer,
        ForeignKey("initial_quiz_questions.id"),
        nullable=False
    )

    subtopic_id = Column(
        Integer,
        ForeignKey("subtopics.id"),
        nullable=False
    )

    question_snapshot = Column(
        JSON,
        nullable=False
    )

    selected_option = Column(
        String(1),
        nullable=True
    )

    is_correct = Column(
        Boolean,
        nullable=True
    )

    attempt = relationship(
        "InitialQuizAttempt",
        back_populates="answers"
    )