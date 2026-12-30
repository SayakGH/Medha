from medha.database import SessionLocal
from medha.models.practice import PracticeSession

from ..state import LearningState
from medha.services.agentic.adaptive_generation_service import generate_next_question


def quiz_generator_node(state: LearningState) -> dict:
    """
    MEDHA Quiz Generator Specialist.

    Generates adaptive questions using Gemini,
    with predefined MEDHA questions as fallback.
    """

    action = state["action"]

    if action not in ("adaptive_next", "adaptive_answer"):
        return {
            "current_question": {},
            "error": "Unsupported Quiz Generator action",
        }

    session_id = state.get("session_id")
    learner_id = state.get("learner_id")

    if not session_id or learner_id is None:
        return {
            "current_question": {},
            "error": "Session ID or learner ID is missing",
        }

    try:
        with SessionLocal() as db:

            session = (
                db.query(PracticeSession)
                .filter(
                    PracticeSession.id == session_id,
                    PracticeSession.learner_id == learner_id,
                    PracticeSession.status == "active",
                )
                .first()
            )

            if session is None:
                return {
                    "current_question": {},
                    "error": "Active practice session not found",
                }

            question = generate_next_question(
                db=db,
                session=session,
            )

            return {
                "current_question": question,
                "error": "",
            }

    except ValueError as exc:
        return {
            "current_question": {},
            "error": str(exc),
        }
