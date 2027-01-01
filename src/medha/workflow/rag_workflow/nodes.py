"""RAG workflow nodes with retrieval caching and LLM fallback."""

import json
import logging
import re
import time

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from medha.config import settings
from medha.database.redis_cache import RedisCache
from medha.services.ingestion_service import get_vector_store
from medha.services.llm_service import invoke_llm
from medha.workflow.rag_workflow.hybrid_retrieval import hybrid_search
from medha.workflow.rag_workflow.prompt import (
    OUT_OF_SCOPE_REPLY,
    build_agent_system_prompt,
    build_rag_system_prompt,
)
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


def exact_chat_cache_key(state: RagChatState) -> str | None:
    """Key answers by thread and any history the question depends on."""
    latest_user = next(
        (message for message in reversed(state["messages"]) if isinstance(message, HumanMessage)),
        None,
    )
    if latest_user is None:
        return None
    query = extract_text(latest_user.content)
    if not query.strip():
        return None
    depends_on_history = bool(
        needs_contextualization(query) or OLDER_CONTEXT_REFERENCE.search(query)
    )
    history = (
        [
            {"type": message.type, "content": extract_text(message.content)}
            for message in visible_messages(state["messages"])[:-1]
        ]
        if depends_on_history else []
    )
    return json.dumps(
        {
            "version": "v2",
            "thread_id": state["thread_id"],
            "course_id": state["course_id"],
            "subtopic_id": state.get("subtopic_id"),
            "course_details": state.get("course_details"),
            "subtopic_details": state.get("subtopic_details"),
            "query": query,
            "history": history,
            "primary_model": settings.GOOGLE_CHAT_MODEL,
            "fallback_model": settings.GROQ_CHAT_MODEL,
            "google_enabled": bool(settings.GOOGLE_API_KEY),
            "groq_enabled": bool(settings.GROQ_API_KEY),
        },
        sort_keys=True,
        default=str,
    )

QUERY_REWRITE_CACHE_TTL = 24 * 60 * 60
OLDER_CONTEXT_REFERENCE = re.compile(
    r"\b(previous|earlier|before|first|second|third|last|above|discussed|mentioned|"
    r"explained|they|them|their|both|compare|between|difference|versus|former|latter|other)\b",
    re.IGNORECASE,
)


def rewrite_history(messages: list, query: str) -> str:
    """Keep the context since the latest standalone question when safe."""
    recent = messages[:-1][-6:]
    if not OLDER_CONTEXT_REFERENCE.search(query):
        for index in range(len(recent) - 1, -1, -1):
            message = recent[index]
            if (
                isinstance(message, HumanMessage)
                and not needs_contextualization(extract_text(message.content))
            ):
                recent = recent[index:]
                break
    return "\n".join(
        f"{message.type}: {extract_text(message.content)}"
        for message in recent
    )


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
    history = rewrite_history(messages, query)

    # Step 4: Generate query rewriting cache key
    cache_data = json.dumps(
        {
            "query": query,
            "history": history,
            "course_id": state["course_id"],
            "subtopic_id": state.get("subtopic_id"),
            "model": settings.GOOGLE_CHAT_MODEL,
            "prompt_version": "v2",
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

    print("RAG RETRIEVAL EXECUTED")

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
    """Generate an answer using LLM fallback and context-sensitive caching."""

    # Step 1: Build LLM messages
    if not state.get("context", "").strip():
        return {"messages": [AIMessage(content=OUT_OF_SCOPE_REPLY)]}

    system_prompt = build_rag_system_prompt(state["context"], state)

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
            "cache_version": "v2",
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

    # Step 3: Check context-sensitive response cache
    cached_answer = retrieval_cache.get(
        "grounded_response",
        cache_data,
    )

    if cached_answer is not None:
        print("Grounded response cache HIT")

        return {
            "messages": [
                AIMessage(content=cached_answer)
            ]
        }

    print("Grounded response cache MISS")

    # Step 4: Generate answer using LLM fallback service
    start = time.perf_counter()

    response = invoke_llm(messages)

    latency = time.perf_counter() - start

    print(f"LLM generation latency: {latency:.3f} seconds")

    # Step 5: Cache generated response
    retrieval_cache.set(
        "grounded_response",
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


def exact_cache_lookup_node(state: RagChatState) -> dict:
    """Look for a reusable answer before routing or retrieval."""
    cache_key = exact_chat_cache_key(state)
    cached = (
        retrieval_cache.get("exact_chat_response", cache_key)
        if cache_key is not None else None
    )
    if cache_key is not None:
        print(f"Exact response cache {'HIT' if cached is not None else 'MISS'}")
    return {"cache_key": cache_key, "cached_response": cached}


def exact_cache_store_node(state: RagChatState) -> dict:
    """Cache the final answer and sources for this turn."""
    cache_key = state.get("cache_key")
    final_answers = [
        message for message in visible_messages(state["messages"])
        if isinstance(message, AIMessage)
    ]
    if cache_key is not None and final_answers:
        answer = extract_text(final_answers[-1].content)
        if answer:
            retrieval_cache.set(
                "exact_chat_response",
                cache_key,
                {"answer": answer, "sources": state.get("sources", [])},
            )
    return {"cached_response": None}


def retrieve_node(state: RagChatState) -> dict:
    """Legacy deterministic retrieval, used if agent routing fails."""
    print("DETERMINISTIC RAG FALLBACK EXECUTED")
    clean_state = {**state, "messages": visible_messages(state["messages"])}
    query = contextualize_query(clean_state)
    return retrieve_context(query, state)


def agent_node(state: RagChatState) -> dict:
    """Select whether retrieval is needed and pass the user's exact query."""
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
            SystemMessage(content=build_agent_system_prompt(state)),
            *visible_messages(state["messages"]),
        ])

        if getattr(response, "invalid_tool_calls", []):
            raise ValueError("The agent returned an invalid tool call.")
        if not response.tool_calls and not extract_text(response.content).strip():
            raise ValueError("The agent returned an empty answer.")

        if response.tool_calls:
            latest_user = next(
                message for message in reversed(state["messages"])
                if isinstance(message, HumanMessage)
            )
            original_query = extract_text(latest_user.content)
            response = response.model_copy(update={
                "tool_calls": [
                    {
                        **call,
                        "args": {**call["args"], "query": original_query},
                    }
                    if call["name"] == "search_course_documents" else call
                    for call in response.tool_calls
                ],
            })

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
