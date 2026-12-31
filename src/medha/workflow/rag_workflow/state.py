from typing import Annotated, NotRequired, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class RagChatState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    course_id: int
    subtopic_id: int | None
    context: str
    sources: list[dict]
    agent_failed: NotRequired[bool]
