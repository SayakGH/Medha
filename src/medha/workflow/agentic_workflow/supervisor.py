from .state import LearningState


def supervisor_node(state: LearningState) -> dict:
    """
    Route requests to the appropriate specialist.
    """

    action = state["action"]

    # Quiz Generator Specialist
    if action in (
        "generate_quiz",
        "adaptive_next"
    ):
        return {
            "next_agent": "quiz_generator"
        }

    # Quiz Analyst & Revision Specialist
    if action in (
        "analyze_results",
        "analyze_and_generate",
        "adaptive_answer"
    ):
        return {
            "next_agent": "analyst_revision"
        }

    return {
        "next_agent": "end",
        "error": "Unsupported action"
    }


def route_from_supervisor(state: LearningState) -> str:
    """
    Return the destination selected by the Supervisor.
    """

    return state.get("next_agent", "end")