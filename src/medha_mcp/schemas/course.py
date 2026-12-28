from pydantic import BaseModel, ConfigDict


class SubtopicResponse(BaseModel):
    id: int
    title: str
    description: str | None
    sequence_order: int

    model_config = ConfigDict(from_attributes=True)