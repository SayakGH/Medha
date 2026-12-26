from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


AnswerOption = Literal["A", "B", "C", "D"]


class AssessmentQuestion(BaseModel):
    id: int
    subtopic_id: int
    question: str

    option_a: str
    option_b: str
    option_c: str
    option_d: str


class AssessmentStartResponse(BaseModel):
    attempt_id: int
    course_id: int
    status: str
    total_questions: int

    questions: list[AssessmentQuestion]


class AnswerSubmission(BaseModel):
    question_id: int
    selected_option: AnswerOption


class AssessmentSubmitRequest(BaseModel):
    answers: list[AnswerSubmission] = Field(
        default_factory=list
    )


class SubtopicPerformance(BaseModel):
    subtopic_id: int
    subtopic_title: str

    total_questions: int
    attempted_questions: int
    correct_answers: int

    accuracy: float | None
    classification: str
    suggested_action: str


class AssessmentReport(BaseModel):
    attempt_id: int
    learner_id: int
    course_id: int
    course_title: str

    status: str
    started_at: datetime
    submitted_at: datetime

    total_questions: int
    attempted_questions: int
    correct_answers: int

    overall_accuracy: float | None

    subtopic_performance: list[SubtopicPerformance]
    weak_subtopics: list[int]