"""LangChain tool for the existing MEDHA retrieval pipeline."""

from langchain.tools import ToolRuntime, tool

from medha.workflow.rag_workflow.nodes import retrieve_context


@tool(response_format="content_and_artifact")
def search_course_documents(query: str, runtime: ToolRuntime) -> tuple[str, dict]:
    """Search documents in the active course for relevant facts and examples.

    Use for academic questions requiring course material. Provide a
    standalone query that resolves references from conversation history.
    """

    print(f"RAG TOOL EXECUTED: {query}")

    result = retrieve_context(query=query, state=runtime.state)
    return (
        result["context"] or "No relevant course passages found.",
        result,
    )
