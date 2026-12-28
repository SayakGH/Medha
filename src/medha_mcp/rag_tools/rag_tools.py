from medha.database.vector_db import get_vector_store
from medha.services.vector_service import namespace_for_course


def search_course_materials(
    course_id: int,
    query: str,
    subtopic_id: int | None = None,
    top_k: int = 5,
) -> str:
    """
    Search ingested course documents using semantic similarity and metadata filtering.

    Use this tool when a MEDHA learner asks a question about course content
    and you need relevant excerpts from uploaded course materials.

    Args:
        course_id (int):
            The unique ID of the course selected by the learner.
        query (str):
            The learner's question or search query.
        subtopic_id (int | None):
            Optional subtopic ID to restrict the search to a specific subtopic.
        top_k (int):
            Maximum number of matching chunks to return (1 to 20). Defaults to 5.

    Returns:
        str:
            Formatted excerpts from matching course documents with source metadata,
            or a message indicating no matches or an error.
    """
    clean_query = query.strip()
    if not clean_query:
        return "Query is required."

    if not 1 <= top_k <= 20:
        return "Invalid top_k value (must be between 1 and 20)."

    metadata_filter: dict = {"course_id": {"$eq": course_id}}
    if subtopic_id is not None:
        metadata_filter["subtopic_id"] = {"$eq": subtopic_id}

    namespace = namespace_for_course(course_id)

    try:
        results = get_vector_store().similarity_search_with_score(
            query=clean_query,
            k=top_k,
            namespace=namespace,
            filter=metadata_filter,
        )
    except Exception:
        return "Unable to search course materials right now."

    if not results:
        return "No relevant course materials found."

    formatted_chunks: list[str] = []
    for idx, (doc, score) in enumerate(results, start=1):
        meta = doc.metadata or {}
        filename = meta.get("filename", "Unknown")
        chunk_subtopic_id = meta.get("subtopic_id")
        pages = meta.get("page_numbers") or []
        headings = meta.get("headings") or []

        header_parts = [f"[{idx}] Source: {filename}"]
        if chunk_subtopic_id is not None:
            header_parts.append(f"Subtopic ID: {chunk_subtopic_id}")
        if pages:
            header_parts.append(f"Pages: {', '.join(str(p) for p in pages)}")
        if headings:
            header_parts.append(f"Headings: {' > '.join(str(h) for h in headings)}")
        header_parts.append(f"Score: {score:.4f}")

        formatted_chunks.append(f"{' | '.join(header_parts)}\n{doc.page_content}")

    return "\n\n---\n\n".join(formatted_chunks)
