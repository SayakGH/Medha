from typing import Any

from ..tools.analytics_tools import (
    calculate_weighted_accuracy,
    classify_revision_status,
)


def create_revision_plan(
    quiz_results: dict[str, list[dict[str, int]]]
) -> list[dict[str, Any]]:
    """
    Create a topic-wise revision plan from quiz attempts.

    Expected input:
    {
        "Pandas": [
            {"correct": 4, "questions": 10}
        ],
        "Python": [
            {"correct": 8, "questions": 10}
        ]
    }
    """

    revision_plan = []

    for topic, attempts in quiz_results.items():

        accuracy = calculate_weighted_accuracy(attempts)

        status = classify_revision_status(accuracy)

        if status == "Review Needed":
            recommendation = f"Revise {topic} fundamentals and practice again."

        elif status == "Practice Recommended":
            recommendation = f"Practice additional questions on {topic}."

        elif status == "On Track":
            recommendation = f"Continue regular practice on {topic}."

        else:
            recommendation = f"Complete an assessment on {topic} first."

        revision_plan.append({
            "topic": topic,
            "accuracy": accuracy,
            "status": status,
            "recommendation": recommendation
        })

    priority = {
        "Review Needed": 0,
        "Practice Recommended": 1,
        "No Attempts": 2,
        "On Track": 3
    }

    revision_plan.sort(
        key=lambda item: (
            priority[item["status"]],
            item["accuracy"] if item["accuracy"] is not None else 100
        )
    )

    return revision_plan
