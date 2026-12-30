from typing import Any


APPROVED_QUESTIONS = {
    "Python": [
        {
            "question": "Which keyword defines a function in Python?",
            "options": ["func", "define", "def", "function"],
            "correct_answer": "def",
            "source_id": "PY-001"
        },
        {
            "question": "Which data type is mutable?",
            "options": ["tuple", "list", "str", "int"],
            "correct_answer": "list",
            "source_id": "PY-002"
        }
    ],
    "Pandas": [
        {
            "question": "Which method displays the first rows of a DataFrame?",
            "options": ["head()", "tail()", "info()", "describe()"],
            "correct_answer": "head()",
            "source_id": "PD-001"
        },
        {
            "question": "Which function reads a CSV file in Pandas?",
            "options": ["read_csv()", "open_csv()", "load_csv()", "import_csv()"],
            "correct_answer": "read_csv()",
            "source_id": "PD-002"
        }
    ]
}


def generate_questions(
    topic: str,
    count: int = 2
) -> list[dict[str, Any]]:
    """
    Retrieve predefined practice questions for a topic.

    This is the template-based MVP implementation.
    """

    if count <= 0:
        raise ValueError("Question count must be positive")

    questions = APPROVED_QUESTIONS.get(topic, [])

    if not questions:
        raise ValueError(f"No approved questions for topic: {topic}")

    if count > len(questions):
        raise ValueError(
            f"Only {len(questions)} approved questions available"
        )

    return [question.copy() for question in questions[:count]]