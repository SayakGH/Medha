"""Shared transaction operations for route repositories."""

from sqlalchemy.orm import Session


class BaseRepository:
    def __init__(self, db: Session):
        self.db = db

    def save(self, entity):
        self.db.add(entity)
        self.db.commit()
        self.db.refresh(entity)
        return entity

    def save_many(self, entities):
        self.db.add_all(entities)
        self.db.commit()
        for entity in entities:
            self.db.refresh(entity)
        return entities

    def commit_changes(self, entity=None):
        self.db.commit()
        if entity is not None:
            self.db.refresh(entity)
        return entity

    def rollback(self):
        self.db.rollback()

    def reset_after_external_commit(self):
        self.db.rollback()
        self.db.expire_all()

    def delete(self, entity):
        self.db.delete(entity)
        self.db.commit()
