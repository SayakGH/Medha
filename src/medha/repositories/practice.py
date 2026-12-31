"""Persistence operations for practice routes."""

from datetime import datetime, timezone
from medha.models.practice import PracticeQuestion, PracticeSession

from .base import BaseRepository


class PracticeRepository(BaseRepository):
    def practice_session(self, session_id, learner_id):
        return self.db.query(PracticeSession).filter_by(id=session_id, learner_id=learner_id).first()

    def practice_sessions_for_course(self, course_id, learner_id):
        return self.db.query(PracticeSession).filter_by(
            course_id=course_id, learner_id=learner_id
        ).order_by(PracticeSession.created_at.desc()).all()

    def finish_practice_session(self, session):
        if session.status == "active":
            session.status = "finished"
            session.finished_at = datetime.now(timezone.utc)
            self.commit_changes(session)

    def answered_practice_count(self, session_id):
        return self.db.query(PracticeQuestion).filter(
            PracticeQuestion.session_id == session_id,
            PracticeQuestion.answered_at.isnot(None),
        ).count()

    def practice_questions(self, session_id):
        return self.db.query(PracticeQuestion).filter_by(
            session_id=session_id
        ).order_by(PracticeQuestion.position).all()

    def practice_question(self, session_id, question_id):
        return self.db.query(PracticeQuestion).filter_by(
            id=question_id, session_id=session_id
        ).first()

    def latest_practice_question(self, session_id):
        return self.db.query(PracticeQuestion).filter_by(
            session_id=session_id
        ).order_by(PracticeQuestion.position.desc()).first()

    def answered_practice_questions(self, session_id):
        return self.db.query(PracticeQuestion).filter(
            PracticeQuestion.session_id == session_id,
            PracticeQuestion.answered_at.isnot(None),
        ).all()
