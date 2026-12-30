from medha.database import SessionLocal
from medha.services.progress_service import (
    baseline,
    metrics,
)
from medha.models.subtopic import Subtopic

from ..state import LearningState
from medha.services.agentic.adaptive_evaluation_service import (
    evaluate_adaptive_answer,
)


def analyst_revision_node(state: LearningState) -> dict:
    """
    MEDHA Analyst & Revision Specialist.

    Responsibilities:
    1. Evaluate adaptive answers.
    2. Analyze learner progress.
    3. Compare practice results with the initial baseline.
    4. Generate subtopic-wise revision recommendations.
    """

    action = state["action"]

    learner_id = state.get("learner_id")
    course_id = state.get("course_id")

    if learner_id is None or course_id is None:
        return {
            "error": "Learner ID or course ID is missing",
        }

    # -------------------------------------------------
    # WORKFLOW 1: ADAPTIVE ANSWER EVALUATION
    # -------------------------------------------------

    if action == "adaptive_answer":

        session_id = state.get("session_id")
        question_id = state.get("question_id")
        selected_answer = state.get("selected_answer")

        if (
            not session_id
            or question_id is None
            or selected_answer is None
        ):
            return {
                "evaluation_result": {},
                "error": "Missing adaptive answer details",
            }

        try:
            result = evaluate_adaptive_answer(
                session_id=session_id,
                learner_id=learner_id,
                question_id=question_id,
                selected_answer=selected_answer,
            )

            return {
                "evaluation_result": result,
                "error": "",
            }

        except ValueError as exc:
            return {
                "evaluation_result": {},
                "error": str(exc),
            }

    # -------------------------------------------------
    # WORKFLOW 2: PERFORMANCE ANALYSIS AND REVISION
    # -------------------------------------------------

    if action not in ("analyze_results", "analyze_and_generate"):
        return {
            "error": "Unsupported Analyst action",
        }

    with SessionLocal() as db:

        initial_baseline = baseline(
            db=db,
            learner_id=learner_id,
            course_id=course_id,
        )

        topic_metrics = metrics(
            db=db,
            learner_id=learner_id,
            course_id=course_id,
        )

        revision_plan = []
        weak_topics = []

        for item in topic_metrics:

            subtopic_id = item["subtopic_id"]

            subtopic = db.get(Subtopic, subtopic_id)

            if subtopic is None:
                continue

            initial_accuracy = item["baseline_accuracy"]
            practice_accuracy = item["practice_accuracy"]

            # Use practice performance when available.
            # Otherwise use the initial assessment baseline.
            accuracy = (
                practice_accuracy
                if practice_accuracy is not None
                else initial_accuracy
            )

            if accuracy is None:
                status = "No Attempts"
                recommendation = (
                    f"Complete practice questions on {subtopic.title}."
                )

            elif accuracy < 60:
                status = "Review Needed"
                recommendation = (
                    f"Revise {subtopic.title} fundamentals "
                    "and practise additional questions."
                )

                weak_topics.append(subtopic.title)

            elif accuracy < 80:
                status = "Practice Recommended"
                recommendation = (
                    f"Continue practising {subtopic.title} "
                    "to improve accuracy."
                )

            else:
                status = "On Track"
                recommendation = (
                    f"Maintain your progress in {subtopic.title}."
                )

            revision_plan.append({
                "subtopic_id": subtopic_id,
                "topic": subtopic.title,
                "baseline_accuracy": initial_accuracy,
                "practice_accuracy": practice_accuracy,
                "improvement_percentage_points":
                    item["improvement_percentage_points"],
                "accuracy": accuracy,
                "status": status,
                "recommendation": recommendation,
            })

        priority = {
            "Review Needed": 0,
            "Practice Recommended": 1,
            "No Attempts": 2,
            "On Track": 3,
        }

        revision_plan.sort(
            key=lambda item: (
                priority[item["status"]],
                item["accuracy"]
                if item["accuracy"] is not None
                else 100,
            )
        )

        return {
            "quiz_results": {
                "baseline": initial_baseline,
                "topic_progress": topic_metrics,
            },
            "weak_topics": weak_topics,
            "revision_plan": revision_plan,
            "error": "",
        }
