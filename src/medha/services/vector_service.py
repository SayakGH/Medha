from pinecone.exceptions import NotFoundException

from medha.database.vector_db import get_pinecone_index


def namespace_for_course(course_id: int) -> str:
    return f"course-{course_id}"


def delete_document_vectors(
    course_id: int,
    document_id: int,
) -> None:

    namespace = namespace_for_course(course_id)

    index = get_pinecone_index()

    try:
        index.delete(
            namespace=namespace,
            filter={
                "document_id": {
                    "$eq": document_id
                }
            },
        )

    except NotFoundException as exc:

        # Only ignore missing namespaces.
        # Other 404 errors should still be raised.
        if "Namespace not found" not in str(exc):
            raise

        # First ingestion: nothing exists to delete.
        return