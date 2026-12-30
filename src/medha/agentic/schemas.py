from typing import Literal

from pydantic import BaseModel, Field


class AgentRequest(BaseModel):
    # Temporary local-development identity fields.
    # Production authentication will supply these.
    learner_id: str
    course_id: str

    action: Literal[
        "generate_quiz",
        "analyze_results",
        "analyze_and_generate"
    ]

    topic: str | None = None

    question_count: int = Field(
        default=2,
        ge=1,
        le=20
    )

class QuizSubmission(BaseModel):
    # Temporary identity fields for local testing
    learner_id: str
    course_id: str
    topic: str
    answers: list[str] = Field(min_length=1)

class AdaptiveAnswerSubmission(BaseModel):
    # Temporary learner identity for local testing
    learner_id: str
    question_id: int = Field(gt=0)
    selected_answer: str = Field(min_length=1)

class AdaptiveTopicsUpdate(BaseModel):
    learner_id: str
    selected_topics: list[str] = Field(min_length=1)


class AdaptiveStopRequest(BaseModel):
    learner_id: str