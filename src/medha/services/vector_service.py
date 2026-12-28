from medha.database.vector_db import get_pinecone_index

def namespace_for_course(course_id: int) -> str:
    return f"course-{course_id}"

def delete_document_vectors(course_id: int, document_id: int) -> None:     
    # Filter delete is scoped to the course namespace.     
    get_pinecone_index().delete(         
        namespace=namespace_for_course(course_id),         
        filter={"document_id": {"$eq": document_id}},     
    )