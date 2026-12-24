from pydantic import BaseModel, ConfigDict, Field


class SubtopicCreate(BaseModel):
    title: str = Field(
        min_length=1,
        max_length=200
    )

    description: str | None = None

    sequence_order: int = Field(
        ge=1
    )


class SubtopicUpdate(BaseModel):
    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=200
    )

    description: str | None = None

    sequence_order: int | None = Field(
        default=None,
        ge=1
    )


class SubtopicResponse(BaseModel):
    id: int
    course_id: int
    title: str
    description: str | None
    sequence_order: int

    model_config = ConfigDict(
        from_attributes=True
    )