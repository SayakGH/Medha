"""Persistence operations for auth routes."""

from sqlalchemy import or_
from medha.models import RefreshToken, User

from .base import BaseRepository


class AuthRepository(BaseRepository):
    def user_by_username_or_email(self, username, email):
        return self.db.query(User).filter(or_(User.username == username, User.email == email)).first()

    def user_by_email(self, email):
        return self.db.query(User).filter(User.email == email).first()

    def refresh_token_for_update(self, token_hash):
        return self.db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).with_for_update().first()

    def add_refresh_token(self, user_id, token_hash, expires_at):
        self.db.add(RefreshToken(user_id=user_id, token_hash=token_hash, expires_at=expires_at, is_revoked=False))
        self.db.commit()

    def revoke_refresh_token_by_id(self, token_id):
        return self.db.query(RefreshToken).filter(
            RefreshToken.id == token_id, RefreshToken.is_revoked.is_(False)
        ).update({"is_revoked": True}, synchronize_session=False)

    def revoke_refresh_token_by_hash(self, token_hash):
        self.db.query(RefreshToken).filter(
            RefreshToken.token_hash == token_hash, RefreshToken.is_revoked.is_(False)
        ).update({"is_revoked": True}, synchronize_session=False)
        self.db.commit()
