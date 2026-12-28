from redis.exceptions import LockError 
from medha.database import SessionLocal 
from medha.database.redis_client import get_redis_client 
from medha.models.document import Document 
from medha.services.ingestion_service import ingest_document 
 
 
def process_document(document_id: int): 
    # Lock must outlive a single normal job; tune timeout for large PDFs. 
    lock = get_redis_client().lock( 
        f"medha:ingest:{document_id}", timeout=3600, blocking=False 
    ) 
    if not lock.acquire(blocking=False): 
        raise RuntimeError("Document is already being ingested") 
    db = SessionLocal() 
    try: 
        document = db.get(Document, document_id) 
        if document is None: 
            return {"status": "deleted"} 
        document.status = "processing" 
        document.ingestion_error = None 
        db.commit() 
        count = ingest_document( 
            document_id=document.id, 
            course_id=document.subtopic.course_id, 
            subtopic_id=document.subtopic_id, 
            blob_path=document.storage_path, 
            filename=document.filename, 
            content_type=document.content_type, 
            uploaded_by=document.uploaded_by, 
        ) 
        document.status = "ready" 
        document.chunk_count = count 
        db.commit() 
        return {"document_id": document_id, "status": "ready", "chunk_count": count} 
    except Exception as exc: 
        db.rollback() 
        document = db.get(Document, document_id) 
        if document: 
            document.status = "failed" 
            document.ingestion_error = str(exc)[:1000] 
            db.commit() 
        raise 
    finally: 
        db.close() 
        try: 
            lock.release() 
        except LockError: 
            pass 