from medha.services.difficulty_service import next_difficulty

def test_difficulty_bounds():
    assert next_difficulty("easy", False) == "easy"
    assert next_difficulty("easy", True) == "medium"
    assert next_difficulty("medium", True) == "hard"
    assert next_difficulty("hard", True) == "hard"
    assert next_difficulty("hard", False) == "medium"
