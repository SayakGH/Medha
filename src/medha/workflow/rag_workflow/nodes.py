"""RAG workflow nodes with retrieval caching and LLM fallback."""

import json
import logging
import time

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from medha.config import settings
from medha.database.redis_cache import RedisCache
from medha.services.ingestion_service import get_vector_store
from medha.services.llm_service import invoke_llm
from medha.workflow.rag_workflow.hybrid_retrieval import hybrid_search
from medha.workflow.rag_workflow.prompt import AGENT_SYSTEM_PROMPT, build_rag_system_prompt
from medha.workflow.rag_workflow.reranking import rerank_documents
from medha.workflow.rag_workflow.rewrite_checker import needs_contextualization
from medha.workflow.rag_workflow.state import RagChatState


logger = logging.getLogger(__name__)

# Cache configuration
retrieval_cache = RedisCache()
RETRIEVAL_CACHE_TTL = 24 * 60 * 60  # 24 hours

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

QUERY_REWRITE_CACHE_TTL = 24 * 60 * 60


def contextualize_query(state: RagChatState) -> str:
    """Rewrite context-dependent queries with caching and fallback."""

    messages = state["messages"]

    user_messages = [
        message
        for message in messages
        if isinstance(message, HumanMessage)
    ]

    if not user_messages:
        return ""

    query = extract_text(user_messages[-1].content).strip()

    if not query:
        return ""

    # Step 1: Skip rewriting for the first question
    if len(user_messages) == 1:
        print("Query rewriting SKIPPED: First question")
        return query

    # Step 2: Skip rewriting for standalone questions
    if not needs_contextualization(query):
        print("Query rewriting SKIPPED: Standalone question")
        return query

    # Step 3: Prepare conversation history
    history = "\n".join(
        f"{message.type}: {extract_text(message.content)}"
        for message in messages[:-1][-6:]
    )

    # Step 4: Generate query rewriting cache key
    cache_data = json.dumps(
        {
            "query": query,
            "history": history,
            "course_id": state["course_id"],
            "subtopic_id": state.get("subtopic_id"),
            "model": settings.GOOGLE_CHAT_MODEL,
            "prompt_version": "v1",
        },
        sort_keys=True,
        default=str,
    )

    # Step 5: Check query rewriting cache
    cached = retrieval_cache.get(
        "query_rewrite",
        cache_data,
    )

    if cached is not None:
        cache_age = time.time() - cached["timestamp"]

        if cache_age < QUERY_REWRITE_CACHE_TTL:
            print("Query rewriting cache HIT")
            return cached["rewritten_query"]

    print("Query rewriting cache MISS")

    # Step 6: Build rewriting prompt
    prompt = (
        "Rewrite the latest question as a standalone question "
        "only if it depends on conversation history.\n\n"
        "Rules:\n"
        "1. Return standalone questions unchanged.\n"
        "2. Resolve references using conversation history.\n"
        "3. Preserve the original meaning and intent.\n"
        "4. Do not introduce new information.\n"
        "5. Do not answer the question.\n"
        "6. Return only the standalone question.\n\n"
        f"Conversation history:\n{history}\n\n"
        f"Latest question: {query}"
    )

    # Step 7: Invoke rewriting LLM
    start = time.perf_counter()

    try:
        query_rewrite_llm = ChatGoogleGenerativeAI(
            model=settings.GOOGLE_CHAT_MODEL,
            google_api_key=settings.GOOGLE_API_KEY,
            max_tokens=128,
            max_retries=0,
        )
        response = query_rewrite_llm.invoke([
            HumanMessage(content=prompt)
        ])

        rewritten_query = extract_text(response.content).strip()

        latency = time.perf_counter() - start

        print(f"Query rewriting latency: {latency:.3f} seconds")

        # Handle empty model responses
        if not rewritten_query:
            print("Query rewriting returned empty response")
            return query

        print(f"Original query: {query}")
        print(f"Rewritten query: {rewritten_query}")

    except Exception as exc:
        latency = time.perf_counter() - start

        print(f"Query rewriting failed after {latency:.3f} seconds")
        print(f"Query rewriting error: {exc}")
        print("Falling back to original query")

        return query

    # Step 8: Cache successfully rewritten query
    retrieval_cache.set(
        "query_rewrite",
        cache_data,
        {
            "rewritten_query": rewritten_query,
            "timestamp": time.time(),
        },
    )

    return rewritten_query

def retrieve_context(query: str, state: RagChatState) -> dict:
    """Retrieve course-scoped chunks using the existing cached RAG pipeline."""

    print("DETERMINISTIC RAG FALLBACK EXECUTED")

    query = query.strip()
    if not query:
        return {"context": "", "sources": []}

    # Generate cache key
    cache_data = json.dumps(
        {
            "query": query,
            "course_id": state["course_id"],
            "subtopic_id": state.get("subtopic_id"),
            "k": 4,
            "retrieval_strategy": "hybrid_keyword_rrf_google_rerank_v2",
            "rerank_model": settings.GOOGLE_CHAT_MODEL,
            "rerank_enabled": bool(settings.GOOGLE_API_KEY),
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

    # Step 5: Fuse candidates, then rerank the best passages
    candidates = hybrid_search(get_vector_store(), query, metadata_filter, k=12)
    docs = rerank_documents(query, candidates, k=4)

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
            "course_id": state["course_id"],
            "subtopic_id": state.get("subtopic_id"),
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


def visible_messages(messages):
    """Keep only user messages and final assistant messages."""
    return [
        message for message in messages
        if isinstance(message, HumanMessage)
        or (
            isinstance(message, AIMessage)
            and not message.tool_calls
            and not getattr(message, "invalid_tool_calls", [])
        )
    ]


def retrieve_node(state: RagChatState) -> dict:
    """Legacy deterministic retrieval, used if agent routing fails."""
    clean_state = {**state, "messages": visible_messages(state["messages"])}
    query = contextualize_query(clean_state)
    return retrieve_context(query, state)


def agent_node(state: RagChatState) -> dict:
    """Select whether retrieval is needed and formulate a standalone query."""
    # Local import avoids a circular dependency with the retrieval tool.
    from medha.workflow.rag_workflow.tools import search_course_documents

    print("AGENT NODE EXECUTED")

    try:
        llm = ChatGoogleGenerativeAI(
            model=settings.GOOGLE_CHAT_MODEL,
            google_api_key=settings.GOOGLE_API_KEY,
            max_retries=0,
        )
        llm_with_tools = llm.bind_tools([search_course_documents])
        response = llm_with_tools.invoke([
            SystemMessage(content=AGENT_SYSTEM_PROMPT),
            *visible_messages(state["messages"]),
        ])

        if getattr(response, "invalid_tool_calls", []):
            raise ValueError("The agent returned an invalid tool call.")
        if not response.tool_calls and not extract_text(response.content).strip():
            raise ValueError("The agent returned an empty answer.")

        return {"messages": [response], "agent_failed": False}

    except Exception:
        logger.warning(
            "Agent routing failed; falling back to deterministic RAG.",
            exc_info=True,
        )
        return {"agent_failed": True}


def generate_after_tools(state: RagChatState) -> dict:
    """Collect the current tool batch and reuse cached answer generation."""
    results = []

    for message in reversed(state["messages"]):
        if not isinstance(message, ToolMessage):
            break
        if isinstance(message.artifact, dict):
            results.append(message.artifact)

    results.reverse()

    context = "\n\n---\n\n".join(
        result["context"]
        for result in results
        if result.get("context")
    )

    sources = {}
    for result in results:
        for source in result.get("sources", []):
            key = (source["document_id"], source["subtopic_id"])
            sources[key] = source

    generation_state = {
        **state,
        "messages": visible_messages(state["messages"]),
        "context": context,
        "sources": list(sources.values()),
    }
    response = generate_node(generation_state)

    return {
        **response,
        "context": context,
        "sources": list(sources.values()),
    }


def generate_after_fallback(state: RagChatState) -> dict:
    """Use the original generation service with clean conversation history."""
    return generate_node({
        **state,
        "messages": visible_messages(state["messages"]),
    })
