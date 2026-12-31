"""Route-specific repositories sharing a request-scoped database session."""

from .auth import AuthRepository
from .users import UserRepository
from .courses import CourseRepository
from .subtopics import SubtopicRepository
from .documents import DocumentRepository
from .initial_quiz import InitialQuizRepository
from .assessment import AssessmentRepository
from .practice import PracticeRepository
from .chat import ChatRepository

__all__ = [
    "AuthRepository",
    "UserRepository",
    "CourseRepository",
    "SubtopicRepository",
    "DocumentRepository",
    "InitialQuizRepository",
    "AssessmentRepository",
    "PracticeRepository",
    "ChatRepository",
]
