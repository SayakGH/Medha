"""LangChain tool for the existing MEDHA retrieval pipeline."""

from langchain.tools import ToolRuntime, tool

from medha.workflow.rag_workflow.nodes import (
    contextualize_query,
    retrieve_context,
    visible_messages,
)


@tool(response_format="content_and_artifact")
def search_course_documents(query: str, runtime: ToolRuntime) -> tuple[str, dict]:
    """Search documents in the active course for relevant facts and examples.

    Use for academic questions requiring course material. Pass the latest
    user message exactly as the query. This tool resolves follow-up references.
    """

    print(f"RAG TOOL EXECUTED: {query}")

    clean_state = {
        **runtime.state,
        "messages": visible_messages(runtime.state["messages"]),
    }
    for index in range(len(clean_state["messages"]) - 1, -1, -1):
        if clean_state["messages"][index].type == "human":
            clean_state["messages"][index] = clean_state["messages"][index].model_copy(
                update={"content": query}
            )
            break
    search_query = contextualize_query(clean_state)
    result = retrieve_context(query=search_query, state=runtime.state)
    return (
        result["context"] or "No relevant course passages found.",
        result,
    )
