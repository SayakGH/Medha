from collections import defaultdict

from medha.schemas.assessment import (
    AssessmentReport,
    SubtopicPerformance
)


def classify_performance(accuracy: float | None):

    if accuracy is None:
        return (
            "No attempts",
            "Complete the assessment questions"
        )

    if accuracy < 60:
        return (
            "Review Needed",
            "Revisit notes and complete a new practice set"
        )

    if accuracy < 80:
        return (
            "Practice Recommended",
            "Work through targeted examples and retry"
        )

    return (
        "On Track",
        "Continue periodic review"
    )


def generate_assessment_report(attempt, course):

    grouped = defaultdict(list)

    for answer in attempt.answers:

        grouped[answer.subtopic_id].append(answer)

    subtopic_performance = []
    weak_subtopics = []

    total_questions = 0
    attempted_questions = 0
    correct_answers = 0

    for subtopic_id, answers in grouped.items():

        total = len(answers)

        attempted = sum(
            answer.selected_option is not None
            for answer in answers
        )

        correct = sum(
            answer.is_correct is True
            for answer in answers
        )

        accuracy = (
            round((correct / attempted) * 100, 2)
            if attempted > 0
            else None
        )

        classification, action = classify_performance(
            accuracy
        )

        subtopic_title = answers[0].question_snapshot[
            "subtopic_title"
        ]

        subtopic_performance.append(
            SubtopicPerformance(
                subtopic_id=subtopic_id,
                subtopic_title=subtopic_title,
                total_questions=total,
                attempted_questions=attempted,
                correct_answers=correct,
                accuracy=accuracy,
                classification=classification,
                suggested_action=action
            )
        )

        if classification == "Review Needed":
            weak_subtopics.append(subtopic_id)

        total_questions += total
        attempted_questions += attempted
        correct_answers += correct

    overall_accuracy = (
        round(
            (correct_answers / attempted_questions) * 100,
            2
        )
        if attempted_questions > 0
        else None
    )

    return AssessmentReport(
        attempt_id=attempt.id,
        learner_id=attempt.learner_id,
        course_id=course.id,
        course_title=course.title,
        status=attempt.status,
        started_at=attempt.started_at,
        submitted_at=attempt.submitted_at,
        total_questions=total_questions,
        attempted_questions=attempted_questions,
        correct_answers=correct_answers,
        overall_accuracy=overall_accuracy,
        subtopic_performance=subtopic_performance,
        weak_subtopics=weak_subtopics
    )