from typing import Literal
from pydantic import BaseModel, Field


class TopicsRequest(BaseModel):
    topic_ids: list[int] = Field(min_length=1)


class PracticeStartRequest(TopicsRequest):
    question_count: Literal[5, 10, 15, 20] = 10


class AnswerRequest(BaseModel):
    question_id: int
    selected_option: Literal["A", "B", "C", "D"]


class QuestionPublic(BaseModel):
    id: int
    position: int
    subtopic_id: int
    difficulty: str
    question: str
    options: dict[str, str]


class PracticeStart(BaseModel):
    session_id: str
    status: str
    topic_ids: list[int]
    question_count: int


class AnswerResult(BaseModel):
    correct: bool
    explanation: str
    next_difficulty: str
    answered_count: int
    question_count: int
    session_finished: bool = False


class TopicMetric(BaseModel):
    subtopic_id: int
    baseline_accuracy: float | None
    practice_accuracy: float | None
    improvement_percentage_points: float | None
    attempted: int
    correct: int
    classification: str




class RevisionPlanItem(BaseModel):
    subtopic_id: int
    topic: str

    baseline_accuracy: float | None
    practice_accuracy: float | None
    improvement_percentage_points: float | None

    accuracy: float | None
    status: str
    recommendation: str

class PracticeReport(BaseModel):
    session_id: str
    status: str

    session_metrics_scope: str = "current_session"
    revision_metrics_scope: str = "cumulative_course_practice"

    # Question allocation
    total_questions: int
    total_answered: int
    unattempted: int

    # Performance
    correct: int
    incorrect: int
    accuracy: float | None

    # Completion
    completion_percentage: float
    finished_early: bool

    # Subtopic performance
    topics: list[TopicMetric]

    # Course-wide revision recommendations
    revision_plan: list[RevisionPlanItem] = Field(
        default_factory=list
    )