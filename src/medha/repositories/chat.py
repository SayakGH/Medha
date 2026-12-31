"""Persistence operations for chat routes."""

from medha.models.chat import ChatConversation

from .base import BaseRepository


class ChatRepository(BaseRepository):
    def conversation(self, conversation_id, course_id, user_id):
        return self.db.query(ChatConversation).filter(
            ChatConversation.id == conversation_id,
            ChatConversation.course_id == course_id,
            ChatConversation.user_id == user_id,
        ).first()

    def conversations_for_course(self, course_id, user_id):
        return self.db.query(ChatConversation).filter(
            ChatConversation.course_id == course_id,
            ChatConversation.user_id == user_id,
        ).order_by(ChatConversation.updated_at.desc()).all()
