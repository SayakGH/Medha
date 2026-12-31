import pytest

from medha.services.difficulty_service import adjust_difficulty


def test_difficulty_changes_after_two_matching_answers():
    assert adjust_difficulty("easy", [True]) == "easy"
    assert adjust_difficulty("easy", [True, True]) == "medium"
    assert adjust_difficulty("medium", [True, True]) == "hard"
    assert adjust_difficulty("hard", [True, True]) == "hard"
    assert adjust_difficulty("hard", [False, False]) == "medium"
    assert adjust_difficulty("easy", [False, False]) == "easy"
    assert adjust_difficulty("medium", [True, False]) == "medium"


def test_difficulty_rejects_unknown_level():
    with pytest.raises(ValueError, match="Invalid difficulty"):
        adjust_difficulty("unknown", [True, True])
