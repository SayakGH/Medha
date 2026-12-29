from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from medha.config import settings
from medha.services.ingestion_service import get_vector_store
from medha.workflow.rag_workflow.prompt import build_rag_system_prompt
from medha.workflow.rag_workflow.state import RagChatState


def get_chat_llm():
    """Return the configured chat LLM."""
    if not settings.GOOGLE_API_KEY:
        raise RuntimeError("GOOGLE_API_KEY is required for the RAG chatbot")
    return ChatGoogleGenerativeAI(
        model=settings.GOOGLE_CHAT_MODEL,
        google_api_key=settings.GOOGLE_API_KEY,
    )


def extract_text(content: object) -> str:
    """Normalize LangChain message content into plain text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
            else:
                parts.append(str(item))
        return "\n".join(parts)
    return str(content)


def retrieve_node(state: RagChatState) -> dict:
    """Retrieve relevant course document chunks from ChromaDB."""
    user_messages = [m for m in state["messages"] if isinstance(m, HumanMessage)]
    query = extract_text(user_messages[-1].content) if user_messages else ""

    if state.get("subtopic_id") is not None:
        metadata_filter: dict = {
            "$and": [
                {"course_id": state["course_id"]},
                {"subtopic_id": state["subtopic_id"]},
            ]
        }
    else:
        metadata_filter = {"course_id": state["course_id"]}

    docs = get_vector_store().similarity_search(query, k=4, filter=metadata_filter)

    context_blocks: list[str] = []
    sources: list[dict] = []
    seen_doc_ids: set[int] = set()

    for doc in docs:
        meta = doc.metadata or {}
        filename = meta.get("filename", "unknown")
        context_blocks.append(f"[Source: {filename}]\n{doc.page_content}")

        doc_id = meta.get("document_id")
        sub_id = meta.get("subtopic_id")
        if doc_id is not None and sub_id is not None and doc_id not in seen_doc_ids:
            seen_doc_ids.add(doc_id)
            sources.append(
                {
                    "document_id": int(doc_id),
                    "subtopic_id": int(sub_id),
                    "filename": str(filename),
                }
            )

    return {
        "context": "\n\n---\n\n".join(context_blocks),
        "sources": sources,
    }


def generate_node(state: RagChatState) -> dict:
    """Generate an answer grounded in retrieved course context."""
    system_prompt = build_rag_system_prompt(state.get("context", ""))
    llm = get_chat_llm()
    response = llm.invoke([SystemMessage(content=system_prompt), *state["messages"]])
    return {"messages": [response]}
