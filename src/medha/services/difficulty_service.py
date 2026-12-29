LEVELS = ("easy", "medium", "hard")

def next_difficulty(current: str, correct: bool) -> str:
    index = LEVELS.index(current)
    return LEVELS[min(2, index + 1)] if correct else LEVELS[max(0, index - 1)]
