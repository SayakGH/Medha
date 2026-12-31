from medha.schemas.auth import (
    RefreshTokenRequest,
    TokenResponse,
    UserLogin,
)

from medha.schemas.user import (
    UserCreate,
    UserResponse,
)

from medha.schemas.course import (
    CourseCreate,
    CourseUpdate,
    CourseResponse,
)

from medha.schemas.subtopic import (
    SubtopicCreate,
    SubtopicUpdate,
    SubtopicResponse,
)

from medha.schemas.document import DocumentResponse

from medha.schemas.initial_quiz import (
    QuestionCreate,
    QuestionBulkCreate,
    QuestionUpdate,
    QuestionAdminResponse,
    QuestionLearnerResponse,
    InitialQuizResponse,
)

from medha.schemas.publishing import (
    SubtopicPublishingStatus,
    CoursePublishingStatus,
)

from medha.schemas.assessment import (
    AssessmentQuestion,
    AssessmentStartResponse,
    AnswerSubmission,
    AssessmentSubmitRequest,
    SubtopicPerformance,
    AssessmentReport,
)

from medha.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ChatSource,
    ChatConversationSummary,
    ChatHistoryMessage,
    ChatHistoryResponse,
)

# Adaptive Practice
from medha.schemas.practice import (
    TopicsRequest,
    AnswerRequest,
    QuestionPublic,
    PracticeStart,
    AnswerResult,
    TopicMetric,
    PracticeReport,
)

__all__ = [
    # Authentication
    "UserCreate",
    "UserLogin",
    "UserResponse",
    "TokenResponse",
    "RefreshTokenRequest",

    # Courses
    "CourseCreate",
    "CourseUpdate",
    "CourseResponse",

    # Subtopics
    "SubtopicCreate",
    "SubtopicUpdate",
    "SubtopicResponse",

    # Documents
    "DocumentResponse",

    # Initial Quiz
    "QuestionCreate",
    "QuestionBulkCreate",
    "QuestionUpdate",
    "QuestionAdminResponse",
    "QuestionLearnerResponse",
    "InitialQuizResponse",

    # Publishing
    "SubtopicPublishingStatus",
    "CoursePublishingStatus",

    # Initial Assessment
    "AssessmentQuestion",
    "AssessmentStartResponse",
    "AnswerSubmission",
    "AssessmentSubmitRequest",
    "SubtopicPerformance",
    "AssessmentReport",

    # RAG Chat
    "ChatRequest",
    "ChatResponse",
    "ChatSource",
    "ChatConversationSummary",
    "ChatHistoryMessage",
    "ChatHistoryResponse",

    # Adaptive Practice
    "TopicsRequest",
    "AnswerRequest",
    "QuestionPublic",
    "PracticeStart",
    "AnswerResult",
    "TopicMetric",
    "PracticeReport",
]