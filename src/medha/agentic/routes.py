from uuid import uuid4

from fastapi import APIRouter, HTTPException

from .graph import graph

from .schemas import (
    AgentRequest,
    QuizSubmission,
    AdaptiveAnswerSubmission,
    AdaptiveTopicsUpdate,
    AdaptiveStopRequest,
)

from .services.scoring_service import score_quiz

from .tools.analytics_tools import save_quiz_attempt

from .services.adaptive_report_service import (
    get_adaptive_report,
)

from .services.learner_progress_service import (
    get_learner_progress,
)

from .services.adaptive_session_service import (
    update_adaptive_topics,
    stop_adaptive_session,
)


router = APIRouter(
    prefix="/api/v1/agents",
    tags=["Agentic AI"]
)


# ============================================================
# LANGGRAPH EXECUTION HELPER
# ============================================================

def invoke_agent_graph(
    state: dict,
    session_id: int | None = None
) -> dict:
    """
    Execute LangGraph using an isolated checkpoint thread.

    Each HTTP request gets a unique thread ID to prevent
    stale graph state from affecting subsequent requests.

    SQLite remains the source of truth for quiz progress.
    """

    learner_id = state["learner_id"]

    if session_id is not None:
        thread_id = (
            f"medha-{learner_id}-session-"
            f"{session_id}-{uuid4().hex}"
        )
    else:
        thread_id = (
            f"medha-{learner_id}-{uuid4().hex}"
        )

    config = {
        "configurable": {
            "thread_id": thread_id
        }
    }

    result = graph.invoke(
        state,
        config=config
    )

    return result["final_response"]


# ============================================================
# GENERAL AGENTIC WORKFLOW
# ============================================================

@router.post("/execute")
def execute_agent(request: AgentRequest):
    """
    Execute the Supervisor-based LangGraph workflow.
    """

    state = request.model_dump(exclude_none=True)

    try:
        response = invoke_agent_graph(state)

        if response.get("error"):
            raise HTTPException(
                status_code=400,
                detail=response["error"]
            )

        return response

    except HTTPException:
        raise

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )


# ============================================================
# INITIAL QUIZ SUBMISSION
# ============================================================

@router.post("/quiz/submit")
def submit_quiz(request: QuizSubmission):
    """
    Score a predefined quiz and save its result.
    """

    try:
        result = score_quiz(
            topic=request.topic,
            answers=request.answers
        )

        attempt_id = save_quiz_attempt(
            learner_id=request.learner_id,
            course_id=request.course_id,
            topic=request.topic,
            correct=result["correct"],
            questions=result["questions"]
        )

        return {
            "attempt_id": attempt_id,
            **result
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )


# ============================================================
# ADAPTIVE ANSWER SUBMISSION
# ============================================================

@router.post("/practice/{session_id}/answer")
def submit_adaptive_answer(
    session_id: int,
    request: AdaptiveAnswerSubmission
):
    """
    Evaluate an adaptive answer through LangGraph.

    If the session remains active, generate the next question.
    """

    state = {
        "learner_id": request.learner_id,
        "course_id": "",
        "action": "adaptive_answer",
        "session_id": session_id,
        "question_id": request.question_id,
        "selected_answer": request.selected_answer
    }

    try:
        response = invoke_agent_graph(
            state,
            session_id=session_id
        )

        evaluation = response.get("evaluation_result")

        if not evaluation:
            raise HTTPException(
                status_code=400,
                detail=(
                    response.get("error")
                    or "Answer evaluation failed"
                )
            )

        # Evaluation has already been persisted.
        # Failure to generate the next question must not
        # invalidate the completed answer.

        next_question = response.get("current_question")

        return {
            "evaluation": evaluation,
            "next_question": next_question,
            "next_question_error": (
                response.get("error") or None
            )
        }

    except HTTPException:
        raise

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )


# ============================================================
# NEXT ADAPTIVE QUESTION
# ============================================================

@router.post("/practice/{session_id}/next")
def get_next_adaptive_question(
    session_id: int,
    learner_id: str
):
    """
    Retrieve or generate the next question through LangGraph.
    """

    state = {
        "learner_id": learner_id,
        "course_id": "",
        "action": "adaptive_next",
        "session_id": session_id
    }

    try:
        response = invoke_agent_graph(
            state,
            session_id=session_id
        )

        if response.get("error"):
            raise HTTPException(
                status_code=400,
                detail=response["error"]
            )

        question = response.get("current_question")

        if not question:
            raise HTTPException(
                status_code=400,
                detail="No adaptive question available"
            )

        return question

    except HTTPException:
        raise

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )


# ============================================================
# ADAPTIVE SESSION REPORT
# ============================================================

@router.get("/practice/{session_id}/report")
def get_practice_report(
    session_id: int,
    learner_id: str
):
    """
    Retrieve an adaptive quiz performance report.
    """

    try:
        return get_adaptive_report(
            session_id=session_id,
            learner_id=learner_id
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc)
        )


# ============================================================
# COMPREHENSIVE LEARNER PROGRESS
# ============================================================

@router.get("/progress")
def get_progress(
    learner_id: str,
    course_id: str
):
    """
    Retrieve cumulative learner progress for a course.
    """

    try:
        return get_learner_progress(
            learner_id=learner_id,
            course_id=course_id
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )


# ============================================================
# UPDATE SELECTED PRACTICE TOPICS
# ============================================================

@router.patch("/practice/{session_id}/topics")
def update_practice_topics(
    session_id: int,
    request: AdaptiveTopicsUpdate
):
    """
    Update selected topics for an active adaptive session.
    """

    try:
        return update_adaptive_topics(
            session_id=session_id,
            learner_id=request.learner_id,
            selected_topics=request.selected_topics
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )


# ============================================================
# MANUAL SESSION STOPPING
# ============================================================

@router.post("/practice/{session_id}/stop")
def stop_practice(
    session_id: int,
    request: AdaptiveStopRequest
):
    """
    Manually stop an active adaptive quiz session.
    """

    try:
        return stop_adaptive_session(
            session_id=session_id,
            learner_id=request.learner_id
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )