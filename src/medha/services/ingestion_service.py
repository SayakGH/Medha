import tempfile
from pathlib import Path

from langchain_community.document_loaders import (
    PyPDFLoader,
    Docx2txtLoader,
    TextLoader,
)
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document as LCDocument

from medha.config.settings import GOOGLE_EMBEDDING_MODEL
from medha.database.vector_db import (
    get_vector_store,
    validate_embedding_dimensions,
)
from medha.services.document_service import get_document
from medha.services.vector_service import (
    delete_document_vectors,
    namespace_for_course,
)

INGESTION_VERSION = "v1"


def load_document(source: Path, suffix: str):
    """
    Load PDF, DOCX, or TXT using LangChain loaders.
    """

    if suffix == ".pdf":
        loader = PyPDFLoader(str(source))

    elif suffix == ".docx":
        loader = Docx2txtLoader(str(source))

    elif suffix == ".txt":
        loader = TextLoader(
            str(source),
            encoding="utf-8",
            autodetect_encoding=True,
        )

    else:
        raise ValueError("Unsupported document type")

    return loader.load()


def source_metadata(chunk) -> dict:
    """
    Extract Pinecone-compatible source metadata.
    """

    page = chunk.metadata.get("page")

    return {
        "page_numbers": (
            [str(int(page) + 1)]
            if page is not None
            else []
        ),
        "headings": [],
    }


def ingest_document(
    document_id: int,
    course_id: int,
    subtopic_id: int,
    blob_path: str,
    filename: str,
    content_type: str,
    uploaded_by: int,
) -> int:

    # 1. Retrieve document from Azure Blob Storage
    content, _ = get_document(blob_path)

    suffix = Path(filename).suffix.lower()

    if suffix not in {".pdf", ".docx", ".txt"}:
        raise ValueError("Unsupported document type")

    with tempfile.TemporaryDirectory() as tmp:

        # 2. Create temporary document
        source = Path(tmp) / ("source" + suffix)
        source.write_bytes(content)

        # 3. Parse document using LangChain
        parsed_documents = load_document(source, suffix)

        # 4. Initialize token-aware text splitter
        splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
            encoding_name="cl100k_base",
            chunk_size=512,
            chunk_overlap=50,
        )

        # 5. Split documents into chunks
        chunks = splitter.split_documents(parsed_documents)

        docs, ids = [], []

        # 6. Attach metadata to each chunk
        for i, chunk in enumerate(chunks):

            text = chunk.page_content.strip()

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

            docs.append(
                LCDocument(
                    page_content=text,
                    metadata=metadata,
                )
            )

            ids.append(
                f"doc-{document_id}-chunk-{i}"
            )

        # 7. Validate extracted content
        if not docs:
            raise ValueError(
                "Document produced no usable text chunks"
            )

        # 8. Validate embedding dimensions
        validate_embedding_dimensions()

        # 9. Delete existing document vectors
        delete_document_vectors(
            course_id,
            document_id,
        )

        # 10. Store chunks and embeddings in Pinecone
        get_vector_store().add_documents(
            documents=docs,
            ids=ids,
            namespace=namespace_for_course(course_id),
        )

        return len(docs)
