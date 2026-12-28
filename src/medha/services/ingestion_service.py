import tempfile 
from pathlib import Path 
from docling.document_converter import DocumentConverter 
from docling.chunking import HybridChunker 
from langchain_core.documents import Document as LCDocument 
from medha.config.settings import GOOGLE_EMBEDDING_MODEL 
from medha.database.vector_db import get_vector_store, validate_embedding_dimensions 
from medha.services.document_service import get_document 
from medha.services.vector_service import delete_document_vectors, namespace_for_course 
 
INGESTION_VERSION = "v1" 
 
 
def source_metadata(chunk) -> dict: 
    pages = sorted({ 
        int(p.page_no) 
        for item in (chunk.meta.doc_items or []) 
        for p in (item.prov or []) 
        if p.page_no is not None 
    }) 
    return { 
        "page_numbers": pages, 
        "headings": [str(h) for h in (chunk.meta.headings or [])], 
    } 
 
 
def ingest_document(document_id: int, course_id: int, subtopic_id: int, 
                    blob_path: str, filename: str, content_type: str, 
                    uploaded_by: int) -> int: 
    content, _ = get_document(blob_path) 
    suffix = Path(filename).suffix.lower() 
    if suffix not in {".pdf", ".docx", ".txt"}: 
        raise ValueError("Unsupported document type") 
 
    with tempfile.TemporaryDirectory() as tmp: 
        source = Path(tmp) / ("source" + suffix) 
        source.write_bytes(content) 
        parsed = DocumentConverter().convert(str(source)).document 
        chunker = HybridChunker(max_tokens=512) 
        docs, ids = [], [] 
        for i, chunk in enumerate(chunker.chunk(dl_doc=parsed)): 
            text = chunker.contextualize(chunk).strip() 
            if not text: 
                continue 
            metadata = { 
                "course_id": course_id, 
                "subtopic_id": subtopic_id, 
                "document_id": document_id, 
                "filename": filename, 
                "chunk_index": i, 
                "content_type": content_type, 
                "uploaded_by": uploaded_by, 
                "source": blob_path, 
                "embedding_model": GOOGLE_EMBEDDING_MODEL, 
                "ingestion_version": INGESTION_VERSION, 
                **source_metadata(chunk), 
            } 
            docs.append(LCDocument(page_content=text, metadata=metadata)) 
            ids.append(f"doc-{document_id}-chunk-{i}") 
 
        if not docs: 
            raise ValueError("Docling produced no usable text chunks") 
        validate_embedding_dimensions()  # Fail before deleting old vectors. 
        delete_document_vectors(course_id, document_id) 
        get_vector_store().add_documents( 
            documents=docs, ids=ids, 
            namespace=namespace_for_course(course_id), 
        ) 
        return len(docs) 