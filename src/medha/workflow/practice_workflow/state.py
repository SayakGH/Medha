from typing import TypedDict

class PracticeState(TypedDict):
    topic_title: str
    difficulty: str
    previous_questions: list[str]
    generated: dict
