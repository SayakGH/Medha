from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


CorrectOption = Literal["A", "B", "C", "D"]
Difficulty = Literal["easy", "medium", "hard"]


class QuestionCreate(BaseModel):

    question: str = Field(min_length=1)

    option_a: str = Field(min_length=1, max_length=500)
    option_b: str = Field(min_length=1, max_length=500)
    option_c: str = Field(min_length=1, max_length=500)
    option_d: str = Field(min_length=1, max_length=500)

    correct_option: CorrectOption

    explanation: str | None = None

    difficulty: Difficulty = "easy"

    @field_validator(
        "question",
        "option_a",
        "option_b",
        "option_c",
        "option_d"
    )
    @classmethod
    def validate_text(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Field cannot be empty")

        return value


class QuestionBulkCreate(BaseModel):

    questions: list[QuestionCreate] = Field(
        min_length=1,
        max_length=100
    )


class QuestionUpdate(BaseModel):

    question: str | None = Field(default=None, min_length=1)

    option_a: str | None = Field(default=None, min_length=1, max_length=500)
    option_b: str | None = Field(default=None, min_length=1, max_length=500)
    option_c: str | None = Field(default=None, min_length=1, max_length=500)
    option_d: str | None = Field(default=None, min_length=1, max_length=500)

    correct_option: CorrectOption | None = None

    explanation: str | None = None

    difficulty: Difficulty | None = None

    @field_validator(
        "question",
        "option_a",
        "option_b",
        "option_c",
        "option_d"
    )
    @classmethod
    def validate_text(cls, value: str | None) -> str | None:
        if value is None:
            return value

        value = value.strip()

        if not value:
            raise ValueError("Field cannot be empty")

        return value


class QuestionAdminResponse(BaseModel):

    id: int
    subtopic_id: int

    question: str

    option_a: str
    option_b: str
    option_c: str
    option_d: str

    correct_option: CorrectOption

    explanation: str | None

    difficulty: Difficulty

    model_config = ConfigDict(from_attributes=True)


class QuestionLearnerResponse(BaseModel):

    id: int
    subtopic_id: int

    question: str

    option_a: str
    option_b: str
    option_c: str
    option_d: str

    difficulty: Difficulty

    model_config = ConfigDict(from_attributes=True)


class InitialQuizResponse(BaseModel):

    course_id: int
    total_questions: int

    questions: list[QuestionLearnerResponse]