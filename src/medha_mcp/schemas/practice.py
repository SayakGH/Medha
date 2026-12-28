from typing import Literal
from pydantic import BaseModel, Field, ConfigDict


class PracticeQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1)
    option_a: str = Field(min_length=1)
    option_b: str = Field(min_length=1)
    option_c: str = Field(min_length=1)
    option_d: str = Field(min_length=1)
    correct_option: Literal["A", "B", "C", "D"]
    explanation: str = Field(min_length=1)


class PracticeQuiz(BaseModel):
    model_config = ConfigDict(extra="forbid")

    questions: list[PracticeQuestion]