from pydantic import BaseModel


class RecommendedTopic(BaseModel):
    subtopic_id: int
    subtopic: str
    accuracy: float | None
    reason: str


class RecommendationResponse(BaseModel):
    recommended_topics: list[RecommendedTopic]