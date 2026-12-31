"""Persistence operations for documents routes."""

from sqlalchemy.orm import sessionmaker
from medha.models.document import Document

from .base import BaseRepository


class DocumentRepository(BaseRepository):
    def ingestion_session_factory(self):
        return sessionmaker(autocommit=False, autoflush=False, bind=self.db.get_bind())

    def documents_for_subtopic(self, subtopic_id):
        return self.db.query(Document).filter(Document.subtopic_id == subtopic_id).all()

    def document_by_id(self, document_id):
        return self.db.query(Document).filter(Document.id == document_id).first()
