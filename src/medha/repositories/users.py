"""Persistence operations for users routes."""

from medha.models import User

from .base import BaseRepository


class UserRepository(BaseRepository):
    def user_by_id(self, user_id):
        return self.db.query(User).filter(User.id == user_id).first()

    def all_users(self):
        return self.db.query(User).all()
