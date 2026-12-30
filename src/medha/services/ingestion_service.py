import logging
from pathlib import Path

from langchain_chroma import Chroma
from langchain_community.document_loaders import Docx2txtLoader, PyPDFLoader, TextLoader
from langchain_core.documents import Document as LangChainDocument
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy.orm import sessionmaker

from medha.config import settings
from medha.database import SessionLocal
from medha.models.document import Document
from medha.services.document_service import _resolve_storage_path
from medha.services.embedding_service import get_embedding_model

logger = logging.getLogger(__name__)

COLLECTION_NAME = "medha_documents"


def get_vector_store() -> Chroma:
    """Return the persisted ChromaDB vector store."""
    persist_dir = Path(settings.CHROMA_PERSIST_DIR)
    persist_dir.mkdir(parents=True, exist_ok=True)
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=get_embedding_model(),
        persist_directory=str(persist_dir),
    )


def load_document_chunks(file_path: Path) -> list[LangChainDocument]:
    """Load a local PDF, DOCX, or TXT file and split it into text chunks."""
    extension = file_path.suffix.lower()
    if extension == ".pdf":
        loader = PyPDFLoader(str(file_path))
    elif extension == ".docx":
        loader = Docx2txtLoader(str(file_path))
    elif extension == ".txt":
        loader = TextLoader(str(file_path), encoding="utf-8")
    else:
        raise ValueError(f"Unsupported file extension for ingestion: {extension}")

    raw_docs = loader.load()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.CHUNK_SIZE,
        chunk_overlap=settings.CHUNK_OVERLAP,
    )
    return splitter.split_documents(raw_docs)


def ingest_document(
    document_id: int,
    session_factory: sessionmaker = SessionLocal,
) -> None:
    """Extract, chunk, embed, and store a document's vectors in ChromaDB."""
    db = session_factory()
    try:
        document = db.query(Document).filter(Document.id == document_id).first()
        if document is None:
            return

        course_id = document.subtopic.course_id
        document.ingestion_status = "processing"
        document.ingestion_error = None
        db.commit()

        file_path = _resolve_storage_path(document.storage_path)
        chunks = load_document_chunks(file_path)

        if not chunks:
            raise ValueError("Document contains no extractable text")

        ids: list[str] = []
        for idx, chunk in enumerate(chunks):
            chunk.metadata.update(
                {
                    "course_id": course_id,
                    "subtopic_id": document.subtopic_id,
                    "document_id": document.id,
                    "filename": document.filename,
                }
            )
            ids.append(f"doc_{document.id}_chunk_{idx}")

        vector_store = get_vector_store()
        vector_store.add_documents(chunks, ids=ids)

        document.ingestion_status = "completed"
        document.ingestion_error = None
        db.commit()
    except Exception as exc:
        logger.exception("Failed to ingest document_id=%s", document_id)
        db.rollback()
        document = db.query(Document).filter(Document.id == document_id).first()
        if document is not None:
            document.ingestion_status = "failed"
            document.ingestion_error = str(exc)
            db.commit()
    finally:
        db.close()


def delete_document_vectors(document_id: int) -> None:
    """Remove all ChromaDB vectors associated with a document."""
    try:
        vector_store = get_vector_store()
        vector_store.delete(where={"document_id": document_id})
    except Exception:
        logger.exception("Failed to delete vectors for document_id=%s", document_id)
