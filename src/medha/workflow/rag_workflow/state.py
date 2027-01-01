from typing import Annotated, NotRequired, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class RagChatState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    course_id: int
    subtopic_id: int | None
    course_details: dict
    subtopic_details: list[dict]
    context: str
    sources: list[dict]
    thread_id: str
    agent_failed: NotRequired[bool]
    cache_key: NotRequired[str | None]
    cached_response: NotRequired[dict | None]
