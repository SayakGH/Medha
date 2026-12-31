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
from langchain_groq import ChatGroq
from langchain_core.messages import AIMessage
from medha.database.redis_cache import RedisCache
retrieval_cache = RedisCache()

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

def contextualize_query(state: RagChatState) -> str:
    """Classify and rewrite follow-up questions using Groq."""

    messages = state["messages"]

    user_messages = [
        m for m in messages if isinstance(m, HumanMessage)
    ]

    if not user_messages:
        return ""

    query = extract_text(user_messages[-1].content)

    # No conversation history: no rewriting required.
    if len(user_messages) == 1:
        return query

    # Use only recent conversation history.
    history = "\n".join(
        f"{m.type}: {extract_text(m.content)}"
        for m in messages[:-1][-6:]
    )

    llm = ChatGroq(
    model=settings.GROQ_MODEL,
    api_key=settings.GROQ_API_KEY,
    temperature=0,
    max_tokens=300,
    reasoning_effort="low",
)

    prompt = (
        "You are a query classification and rewriting assistant.\n"
        "Determine whether the latest question depends on conversation history.\n\n"
        "Rules:\n"
        "1. If the question is standalone, return it unchanged.\n"
        "2. If it is a follow-up, rewrite it into a standalone question.\n"
        "3. Preserve the original meaning and include the specific topic, "
"class, or concept from the conversation when needed.\n"
        "4. Do not answer the question.\n"
        "5. Return ONLY the final standalone question.\n\n"
        f"Conversation history:\n{history}\n\n"
        f"Latest question: {query}"
    )

    try:
    
        start = time.perf_counter()

        response = llm.invoke([
            HumanMessage(content=prompt)
        ])

        latency = time.perf_counter() - start
        print(f"Groq rewriting latency: {latency:.3f} seconds")

        rewritten_query = extract_text(response.content).strip()

        rewritten_query = extract_text(response.content).strip()
        print(f"Original query: {query}")
        print(f"Rewritten query: {rewritten_query}")
        return rewritten_query or query

    except Exception:
        # Avoid reusing potentially incorrect cached follow-up context.
        raise RuntimeError(
            "Query contextualization failed. Please retry."
        )

    
def retrieve_node(state: RagChatState) -> dict:
    """Retrieve course chunks using exact and semantic disk caching."""

    user_messages = [
        m for m in state["messages"]
        if isinstance(m, HumanMessage)
    ]

    query = contextualize_query(state)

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

    embedding_model = get_embedding_model()
    query_embedding = embedding_model.embed_query(query)

    namespace = (
        f"semantic_retrieval:"
        f"{settings.EMBEDDING_PROVIDER}:"
        f"{settings.GOOGLE_EMBEDDING_MODEL}:"
        f"course_{state['course_id']}:"
        f"subtopic_{state.get('subtopic_id')}:"
        f"k4"
    )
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

    # # 3. Existing ChromaDB retrieval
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

    start = time.perf_counter()

    response = llm.invoke(messages)

    latency = time.perf_counter() - start
    print(f"Gemini generation latency: {latency:.3f} seconds")

    retrieval_cache.set(
        "exact_response",
        cache_data,
        extract_text(response.content),
    )

    return {"messages": [response]}

