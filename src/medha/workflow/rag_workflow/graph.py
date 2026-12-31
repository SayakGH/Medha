from contextlib import contextmanager
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from medha.config import settings
from medha.workflow.rag_workflow.nodes import (
    agent_node,
    extract_text,
    generate_after_fallback,
    generate_after_tools,
    retrieve_node,
    visible_messages,
)
from medha.workflow.rag_workflow.tools import search_course_documents
from medha.workflow.rag_workflow.state import RagChatState


def build_thread_id(user_id: int, course_id: int, conversation_id: str) -> str:
    """Scope LangGraph thread IDs to both user and course."""
    return f"user_{user_id}_course_{course_id}_conv_{conversation_id}"


def route_after_agent(state: RagChatState) -> str:
    if state.get("agent_failed"):
        return "fallback"
    return tools_condition(state)


@contextmanager
def _get_compiled_graph():
    db_path = Path(settings.CHAT_CHECKPOINT_DB_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    print("AGENTIC RAG GRAPH ACTIVE")

    builder = StateGraph(RagChatState)
    builder.add_node("agent", agent_node)
    builder.add_node("tools", ToolNode([search_course_documents]))
    builder.add_node("generate", generate_after_tools)
    builder.add_node("retrieve_fallback", retrieve_node)
    builder.add_node("generate_fallback", generate_after_fallback)

    builder.add_edge(START, "agent")
    builder.add_conditional_edges(
        "agent",
        route_after_agent,
        {"tools": "tools", "fallback": "retrieve_fallback", END: END},
    )
    builder.add_edge("tools", "generate")
    builder.add_edge("generate", END)
    builder.add_edge("retrieve_fallback", "generate_fallback")
    builder.add_edge("generate_fallback", END)

    with SqliteSaver.from_conn_string(str(db_path)) as checkpointer:
        yield builder.compile(checkpointer=checkpointer)


def run_course_rag_chat(
    user_id: int,
    course_id: int,
    conversation_id: str,
    message: str,
    subtopic_id: int | None = None,
) -> tuple[str, list[dict]]:
    """Run a turn of the course RAG chatbot and persist state to SQLite."""
    config = {
        "configurable": {
            "thread_id": build_thread_id(user_id, course_id, conversation_id)
        }
    }
    initial_input: RagChatState = {
        "messages": [HumanMessage(content=message)],
        "course_id": course_id,
        "subtopic_id": subtopic_id,
        "context": "",
        "sources": [],
        "agent_failed": False,
    }
    with _get_compiled_graph() as graph:
        result = graph.invoke(initial_input, config=config)

    ai_messages = [
        m for m in visible_messages(result["messages"])
        if isinstance(m, AIMessage)
    ]
    answer = extract_text(ai_messages[-1].content) if ai_messages else ""
    return answer, result.get("sources", [])


def get_conversation_history(
    user_id: int,
    course_id: int,
    conversation_id: str,
) -> list[dict[str, str]]:
    """Load persisted chat messages for a user's course conversation."""
    config = {
        "configurable": {
            "thread_id": build_thread_id(user_id, course_id, conversation_id)
        }
    }
    with _get_compiled_graph() as graph:
        snapshot = graph.get_state(config)

    raw_messages = snapshot.values.get("messages", []) if snapshot and snapshot.values else []
    history: list[dict[str, str]] = []
    for msg in visible_messages(raw_messages):
        if isinstance(msg, HumanMessage):
            history.append({"role": "user", "content": extract_text(msg.content)})
        elif isinstance(msg, AIMessage):
            history.append({"role": "assistant", "content": extract_text(msg.content)})
    return history
