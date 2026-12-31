from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    conversation_id: str | None = None
    subtopic_id: int | None = None


class ChatSource(BaseModel):
    document_id: int
    subtopic_id: int
    filename: str


class ChatResponse(BaseModel):
    conversation_id: str
    course_id: int
    answer: str
    sources: list[ChatSource]


class ChatConversationSummary(BaseModel):
    id: str
    course_id: int
    title: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChatHistoryMessage(BaseModel):
    role: str
    content: str


class ChatHistoryResponse(BaseModel):
    conversation_id: str
    course_id: int
    messages: list[ChatHistoryMessage]
