from medha_mcp.rag_tools.progress_tools import get_learner_progress
from medha_mcp.schemas.recommendation import (
    RecommendedTopic,
    RecommendationResponse
)


def recommend_next_topic(course_id: int, learner_id: int) -> dict:
    """
    Recommend learning subtopics based on a learner's assessment performance.

    Use this tool when a learner asks what to study, revise, or practice
    next based on their performance in a selected MEDHA course.


    Args:
        course_id (int):
            ID of the course currently selected by the learner.

        learner_id (int):
            ID of the authenticated learner whose assessment results
            should be used for recommendations.

    Returns:
        RecommendationResponse:
            A list of recommended subtopics ordered by priority.

            Each recommendation contains:
            - subtopic_id: Unique ID of the subtopic.
            - subtopic: Name of the subtopic.
            - accuracy: Learner's accuracy percentage.
            - reason: Suggested learning action.

    """

    report = get_learner_progress(course_id, learner_id)

    if "error" in report or "message" in report:
        return report

    weak_topics = [
        topic for topic in report["subtopic_performance"]
        if topic["classification"] in (
            "Review Needed",
            "Practice Recommended",
            "No attempts"
        )
    ]

    if not weak_topics:
        return {"message": "Great progress! You can move to the next topic."}

    weak_topics.sort(
        key=lambda topic: topic["accuracy"]
        if topic["accuracy"] is not None else -1
    )

    recommendations = [
        RecommendedTopic(
            subtopic_id=topic["subtopic_id"],
            subtopic=topic["subtopic_title"],
            accuracy=topic["accuracy"],
            reason=topic["suggested_action"]
        )
        for topic in weak_topics
    ]

    return RecommendationResponse(
        recommended_topics=recommendations
    ).model_dump()
