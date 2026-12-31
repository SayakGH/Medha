DIFFICULTY_LEVELS = ("easy", "medium", "hard")


def adjust_difficulty(current_difficulty: str, recent_answers: list[bool]) -> str:
    """Change difficulty after two consecutive answers with the same result."""
    if current_difficulty not in DIFFICULTY_LEVELS:
        raise ValueError("Invalid difficulty")
    if len(recent_answers) < 2:
        return current_difficulty

    last_two = recent_answers[-2:]
    index = DIFFICULTY_LEVELS.index(current_difficulty)
    if all(last_two):
        index = min(index + 1, len(DIFFICULTY_LEVELS) - 1)
    elif not any(last_two):
        index = max(index - 1, 0)
    return DIFFICULTY_LEVELS[index]
