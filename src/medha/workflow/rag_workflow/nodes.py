"""RAG workflow nodes with Redis caching and LLM fallback."""

import json
import time

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from medha.config import settings
from medha.database.redis_cache import RedisCache
from medha.database.semantic_cache import SemanticCache
from medha.services.embedding_service import get_embedding_model
from medha.services.ingestion_service import get_vector_store
from medha.services.llm_service import invoke_llm
from medha.workflow.rag_workflow.prompt import build_rag_system_prompt
from medha.workflow.rag_workflow.state import RagChatState


retrieval_cache = RedisCache()
semantic_cache = SemanticCache(threshold=0.80)

RETRIEVAL_CACHE_TTL = 24 * 60 * 60


def extract_text(content: object) -> str:
    """Convert LangChain message content into plain text."""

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
    """Rewrite follow-up questions into standalone questions using Groq."""

    messages = state["messages"]

    user_messages = [
        message
        for message in messages
        if isinstance(message, HumanMessage)
    ]

    if not user_messages:
        return ""

    query = extract_text(user_messages[-1].content)

    # First question doesn't require contextualization
    if len(user_messages) == 1:
        return query

    # Include the last six messages as conversation history
    history = "\n".join(
        f"{message.type}: {extract_text(message.content)}"
        for message in messages[:-1][-6:]
    )

    llm = ChatGroq(
        model=settings.GROQ_CHAT_MODEL,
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

        rewritten_query = extract_text(response.content).strip()

        print(f"Query rewriting latency: {latency:.3f} seconds")
        print(f"Original query: {query}")
        print(f"Rewritten query: {rewritten_query}")

        return rewritten_query

    except Exception as exc:
        raise RuntimeError(
            "Query contextualization failed. Please retry."
        ) from exc

def retrieve_node(state: RagChatState) -> dict:
    """Retrieve relevant document chunks with exact retrieval caching."""

    # Step 1: Prepare query
    query = contextualize_query(state)

    # Step 2: Generate cache key
    cache_data = json.dumps(
        {
            "query": query,
            "course_id": state["course_id"],
            "subtopic_id": state.get("subtopic_id"),
            "k": 4,
            "embedding_provider": settings.EMBEDDING_PROVIDER,
            "embedding_model": settings.GOOGLE_EMBEDDING_MODEL,
        },
        sort_keys=True,
    )

    # Step 3: Check retrieval cache
    cached = retrieval_cache.get("retrieval", cache_data)

    if cached is not None:
        cache_age = time.time() - cached["timestamp"]

        if cache_age < RETRIEVAL_CACHE_TTL:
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
    # Step 4: Build metadata filter
    if state.get("subtopic_id") is not None:
        metadata_filter = {
            "$and": [
                {"course_id": state["course_id"]},
                {"subtopic_id": state["subtopic_id"]},
            ]
        }
    else:
        metadata_filter = {
            "course_id": state["course_id"]
        }

    # Step 5: Retrieve documents from ChromaDB
    docs = get_vector_store().similarity_search_by_vector(
        query_embedding,
        k=4,
        filter=metadata_filter,
    )

    # Step 6: Extract context and source metadata
    context_blocks = []
    sources = []
    seen_doc_ids = set()

    for doc in docs:
        metadata = doc.metadata or {}

        filename = metadata.get("filename", "unknown")
        document_id = metadata.get("document_id")
        subtopic_id = metadata.get("subtopic_id")

        context_blocks.append(
            f"[Source: {filename}]\n{doc.page_content}"
        )

        # Avoid duplicate source entries
        if (
            document_id is not None
            and subtopic_id is not None
            and document_id not in seen_doc_ids
        ):
            seen_doc_ids.add(document_id)

            sources.append({
                "document_id": int(document_id),
                "subtopic_id": int(subtopic_id),
                "filename": str(filename),
            })

    # Step 7: Build retrieval result
    result = {
        "context": "\n\n---\n\n".join(context_blocks),
        "sources": sources,
    }

    # Step 8: Store result in cache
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
    """Generate an answer using LLM fallback and exact response caching."""

    # Step 1: Build LLM messages
    system_prompt = build_rag_system_prompt(
        state.get("context", "")
    )

    messages = [
        SystemMessage(content=system_prompt),
        *state["messages"],
    ]

    # Step 2: Generate response cache key
    cache_data = json.dumps(
        {
            "primary_model": settings.GOOGLE_CHAT_MODEL,
            "fallback_model": settings.GROQ_CHAT_MODEL,
            "google_enabled": bool(settings.GOOGLE_API_KEY),
            "groq_enabled": bool(settings.GROQ_API_KEY),
            "messages": [
                {
                    "type": message.type,
                    "content": message.content,
                }
                for message in messages
            ],
        },
        sort_keys=True,
        default=str,
    )

    # Step 3: Check exact response cache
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

    # Step 4: Generate answer using LLM fallback service
    start = time.perf_counter()

    response = invoke_llm(messages)

    latency = time.perf_counter() - start

    print(f"LLM generation latency: {latency:.3f} seconds")

    # Step 5: Cache generated response
    retrieval_cache.set(
        "exact_response",
        cache_data,
        extract_text(response.content),
    )

    return {
        "messages": [response]
    }