from contextlib import contextmanager
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from medha.config import settings
from medha.workflow.rag_workflow.nodes import (
    agent_node,
    exact_cache_lookup_node,
    exact_cache_store_node,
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


def route_initial_cache(state: RagChatState) -> str:
    return "cached_answer" if state.get("cached_response") is not None else "agent"


def cached_answer_node(state: RagChatState) -> dict:
    cached = state["cached_response"]
    return {
        "messages": [AIMessage(content=cached["answer"])],
        "sources": cached["sources"],
    }


@contextmanager
def _get_compiled_graph():
    db_path = Path(settings.CHAT_CHECKPOINT_DB_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    print("AGENTIC RAG GRAPH ACTIVE")

    builder = StateGraph(RagChatState)
    builder.add_node("exact_cache_lookup", exact_cache_lookup_node)
    builder.add_node("cached_answer", cached_answer_node)
    builder.add_node("exact_cache_store", exact_cache_store_node)
    builder.add_node("agent", agent_node)
    builder.add_node("tools", ToolNode([search_course_documents]))
    builder.add_node("generate", generate_after_tools)
    builder.add_node("retrieve_fallback", retrieve_node)
    builder.add_node("generate_fallback", generate_after_fallback)

    builder.add_edge(START, "exact_cache_lookup")
    builder.add_conditional_edges(
        "exact_cache_lookup",
        route_initial_cache,
        {"cached_answer": "cached_answer", "agent": "agent"},
    )
    builder.add_edge("cached_answer", END)
    builder.add_conditional_edges(
        "agent",
        route_after_agent,
        {"tools": "tools", "fallback": "retrieve_fallback", END: "exact_cache_store"},
    )
    builder.add_edge("tools", "generate")
    builder.add_edge("generate", "exact_cache_store")
    builder.add_edge("retrieve_fallback", "generate_fallback")
    builder.add_edge("generate_fallback", "exact_cache_store")
    builder.add_edge("exact_cache_store", END)

    with SqliteSaver.from_conn_string(str(db_path)) as checkpointer:
        yield builder.compile(checkpointer=checkpointer)


def run_course_rag_chat(
    user_id: int,
    course_id: int,
    conversation_id: str,
    message: str,
    subtopic_id: int | None = None,
    course_details: dict | None = None,
    subtopic_details: list[dict] | None = None,
) -> tuple[str, list[dict]]:
    """Run a turn of the course RAG chatbot and persist state to SQLite."""
    thread_id = build_thread_id(user_id, course_id, conversation_id)
    config = {
        "configurable": {
            "thread_id": thread_id
        }
    }
    initial_input: RagChatState = {
        "messages": [HumanMessage(content=message)],
        "thread_id": thread_id,
        "course_id": course_id,
        "subtopic_id": subtopic_id,
        "course_details": course_details or {"id": course_id},
        "subtopic_details": subtopic_details or [],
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
    sources = result.get("sources", [])
    return answer, sources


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
