from ..tools.quiz_tools import APPROVED_QUESTIONS


def score_quiz(
    topic: str,
    answers: list[str]
) -> dict:
    """
    Score a predefined quiz using backend answer keys.
    """

    questions = APPROVED_QUESTIONS.get(topic)

    if not questions:
        raise ValueError("Invalid quiz topic")

    if not answers:
        raise ValueError("Answers cannot be empty")

    if len(answers) > len(questions):
        raise ValueError("Too many answers submitted")

    if len(answers) != len(questions):
        raise ValueError(
            "All questions must be answered"
        )

    correct = 0

    for question, answer in zip(questions, answers):
        if answer == question["correct_answer"]:
            correct += 1

    total = len(questions)

    accuracy = round(
        (correct / total) * 100,
        2
    )

    return {
        "topic": topic,
        "correct": correct,
        "questions": total,
        "accuracy": accuracy
    }