from contextlib import contextmanager
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from medha.config import settings
from medha.workflow.rag_workflow.nodes import extract_text, generate_node, retrieve_node
from medha.workflow.rag_workflow.state import RagChatState


def build_thread_id(user_id: int, course_id: int, conversation_id: str) -> str:
    """Scope LangGraph thread IDs to both user and course."""
    return f"user_{user_id}_course_{course_id}_conv_{conversation_id}"


@contextmanager
def _get_compiled_graph():
    db_path = Path(settings.CHAT_CHECKPOINT_DB_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    builder = StateGraph(RagChatState)
    builder.add_node("retrieve", retrieve_node)
    builder.add_node("generate", generate_node)
    builder.add_edge(START, "retrieve")
    builder.add_edge("retrieve", "generate")
    builder.add_edge("generate", END)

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
    }
    with _get_compiled_graph() as graph:
        result = graph.invoke(initial_input, config=config)

    ai_messages = [m for m in result["messages"] if isinstance(m, AIMessage)]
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
    for msg in raw_messages:
        if isinstance(msg, HumanMessage):
            history.append({"role": "user", "content": extract_text(msg.content)})
        elif isinstance(msg, AIMessage):
            history.append({"role": "assistant", "content": extract_text(msg.content)})
    return history
