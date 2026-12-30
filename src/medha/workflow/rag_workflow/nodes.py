from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from medha.database.semantic_cache import SemanticCache
from medha.services.embedding_service import get_embedding_model
from medha.config import settings
from medha.services.ingestion_service import get_vector_store
from medha.workflow.rag_workflow.prompt import build_rag_system_prompt
from medha.workflow.rag_workflow.state import RagChatState
import json
import time
from langchain_core.messages import AIMessage
from medha.database.disk_cache import DiskCache
retrieval_cache = DiskCache()

RETRIEVAL_CACHE_TTL = 24 * 60 * 60
semantic_cache = SemanticCache(threshold=0.80)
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
    """Retrieve course chunks using exact and semantic disk caching."""

    user_messages = [
        m for m in state["messages"]
        if isinstance(m, HumanMessage)
    ]

    query = extract_text(user_messages[-1].content) if user_messages else ""

    cache_data = json.dumps(
        {
            "query": query,
            "course_id": state["course_id"],
            "subtopic_id": state.get("subtopic_id"),
            "k": 4,
        },
        sort_keys=True,
    )

    # 1. Exact retrieval cache
    cached = retrieval_cache.get("retrieval", cache_data)

    if cached is not None:
        if time.time() - cached["timestamp"] < RETRIEVAL_CACHE_TTL:
            print("Retrieval cache HIT")
            return {
                "context": cached["context"],
                "sources": cached["sources"],
            }

    print("Retrieval cache MISS")

    # 2. Semantic cache (only for likely self-contained questions)
    use_semantic_cache = not is_follow_up(query)
    query_embedding = None

    namespace = (
        f"semantic_retrieval:"
        f"{settings.EMBEDDING_PROVIDER}:"
        f"{settings.GOOGLE_EMBEDDING_MODEL}:"
        f"course_{state['course_id']}:"
        f"subtopic_{state.get('subtopic_id')}:"
        f"k4"
    )

    if use_semantic_cache:
        embedding_model = get_embedding_model()
        query_embedding = embedding_model.embed_query(query)

        semantic_result = semantic_cache.get(
            namespace,
            query_embedding,
        )

        if semantic_result is not None:
            print("Semantic cache HIT")

            retrieval_cache.set(
                "retrieval",
                cache_data,
                {
                    "context": semantic_result["context"],
                    "sources": semantic_result["sources"],
                    "timestamp": time.time(),
                },
            )

            return {
                "context": semantic_result["context"],
                "sources": semantic_result["sources"],
            }

        print("Semantic cache MISS")

    # 3. Existing ChromaDB retrieval
    if state.get("subtopic_id") is not None:
        metadata_filter = {
            "$and": [
                {"course_id": state["course_id"]},
                {"subtopic_id": state["subtopic_id"]},
            ]
        }
    else:
        metadata_filter = {"course_id": state["course_id"]}

    if query_embedding is not None:
        docs = get_vector_store().similarity_search_by_vector(
        query_embedding,
        k=4,
        filter=metadata_filter,
    )
    else:
        docs = get_vector_store().similarity_search(
        query,
        k=4,
        filter=metadata_filter,
    )

    context_blocks = []
    sources = []
    seen_doc_ids = set()

    for doc in docs:
        meta = doc.metadata or {}
        filename = meta.get("filename", "unknown")

        context_blocks.append(
            f"[Source: {filename}]\n{doc.page_content}"
        )

        doc_id = meta.get("document_id")
        sub_id = meta.get("subtopic_id")

        if (
            doc_id is not None
            and sub_id is not None
            and doc_id not in seen_doc_ids
        ):
            seen_doc_ids.add(doc_id)

            sources.append(
                {
                    "document_id": int(doc_id),
                    "subtopic_id": int(sub_id),
                    "filename": str(filename),
                }
            )

    context = "\n\n---\n\n".join(context_blocks)

    result = {
        "context": context,
        "sources": sources,
    }

    # 4. Save exact retrieval result
    retrieval_cache.set(
        "retrieval",
        cache_data,
        {
            **result,
            "timestamp": time.time(),
        },
    )

    # 5. Save semantic retrieval result
    if use_semantic_cache and query_embedding is not None:
        semantic_cache.set(
            namespace,
            query,
            query_embedding,
            result,
        )

    return result



def generate_node(state: RagChatState) -> dict:
    """Generate an answer using exact response caching."""

    system_prompt = build_rag_system_prompt(state.get("context", ""))

    messages = [
        SystemMessage(content=system_prompt),
        *state["messages"],
    ]

    # Build a cache key from the complete LLM input.
    cache_data = json.dumps(
        {
            "model": settings.GOOGLE_CHAT_MODEL,
            "messages": [
                {
                    "type": msg.type,
                    "content": msg.content,
                }
                for msg in messages
            ],
        },
        sort_keys=True,
        default=str,
    )

    cached_answer = retrieval_cache.get(
        "exact_response",
        cache_data,
    )

    if cached_answer is not None:
        print("Exact response cache HIT")

        return {
            "messages": [
                AIMessage(content=cached_answer)
            ]
        }

    print("Exact response cache MISS")

    llm = get_chat_llm()
    response = llm.invoke(messages)

    retrieval_cache.set(
        "exact_response",
        cache_data,
        extract_text(response.content),
    )

    return {"messages": [response]}


def is_follow_up(query: str) -> bool:
    """Conservatively identify obvious context-dependent questions."""
    text = query.lower().strip()

    follow_up_phrases = (
        "explain it",
        "tell me more",
        "give me more",
        "what about it",
        "how does it",
        "why is it",
        "what are its",
        "give me examples",
        "give me two examples",
    )

    return any(text.startswith(phrase) for phrase in follow_up_phrases)