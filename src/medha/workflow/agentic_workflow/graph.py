import sqlite3
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import StateGraph, START, END

from medha.config import settings

from .state import LearningState
from .supervisor import supervisor_node, route_from_supervisor
from .agents.quiz_generator import quiz_generator_node
from .agents.analyst_revision import analyst_revision_node

def route_after_analysis(state: LearningState) -> str:
    """
    Route after Analyst & Revision.

    Adaptive answer submission must return its result
    without automatically generating another question.
    """

    if state.get("error"):
        return "response_formatter"

    action = state.get("action")

    # Adaptive answer evaluation ends here.
    if action == "adaptive_answer":
        return "response_formatter"

    # Legacy combined workflow.
    if (
        action == "analyze_and_generate"
        and state.get("weak_topics")
    ):
        return "quiz_generator"

    return "response_formatter"

def response_formatter_node(state: LearningState) -> dict:
    """
    Prepare the final response from graph state.
    """

    response = {
        "action": state["action"],
        "topic": state.get("topic"),
        "revision_plan": state.get("revision_plan", []),
        "questions": state.get("generated_questions", []),
        "current_question": state.get("current_question"),
        "evaluation_result": state.get("evaluation_result")
    }

    if state.get("error"):
        response["error"] = state["error"]

    return {
        "final_response": response
    }


def build_graph(checkpointer=None):
    """
    Build and compile the MEDHA Agentic AI workflow.
    """

    builder = StateGraph(LearningState)

    # Register nodes
    builder.add_node(
        "supervisor",
        supervisor_node
    )

    builder.add_node(
        "quiz_generator",
        quiz_generator_node
    )

    builder.add_node(
        "analyst_revision",
        analyst_revision_node
    )

    builder.add_node(
        "response_formatter",
        response_formatter_node
    )

    # START -> Supervisor
    builder.add_edge(
        START,
        "supervisor"
    )

    # Supervisor conditional routing
    builder.add_conditional_edges(
        "supervisor",
        route_from_supervisor,
        {
            "quiz_generator": "quiz_generator",
            "analyst_revision": "analyst_revision",
            "end": "response_formatter"
        }
    )

    # Analyst conditional routing
    builder.add_conditional_edges(
        "analyst_revision",
        route_after_analysis,
        {
            "quiz_generator": "quiz_generator",
            "response_formatter": "response_formatter"
        }
    )

    # Quiz Generator -> Response Formatter
    builder.add_edge(
        "quiz_generator",
        "response_formatter"
    )

    # Response Formatter -> END
    builder.add_edge(
        "response_formatter",
        END
    )

    return builder.compile(checkpointer=checkpointer)


checkpoint_path = Path(settings.AGENTIC_CHECKPOINT_DB_PATH)
checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
checkpoint_connection = sqlite3.connect(str(checkpoint_path), check_same_thread=False)

checkpointer = SqliteSaver(checkpoint_connection)

graph = build_graph(checkpointer=checkpointer)
