import re
from difflib import SequenceMatcher


STOPWORDS = {
    "what", "which", "when", "where", "why", "how",
    "does", "the", "this", "that", "with", "from",
    "given", "following", "python", "list", "expression",
    "return", "returns", "value", "result", "for",
    "and", "are", "is", "of", "in", "a", "an", "to"
}


def normalize(text: str) -> str:
    return " ".join(
        re.findall(r"[a-z0-9]+", text.lower())
    )


def meaningful_tokens(text: str) -> set[str]:
    return {
        token
        for token in normalize(text).split()
        if token not in STOPWORDS
    }


def is_similar_question(
    question: str,
    existing_question: str,
) -> bool:
    """
    Detect identical wording, near-duplicates,
    and questions with substantial token overlap.
    """

    normalized_new = normalize(question)
    normalized_old = normalize(existing_question)

    if normalized_new == normalized_old:
        return True

    similarity = SequenceMatcher(
        None,
        normalized_new,
        normalized_old,
    ).ratio()

    if similarity >= 0.80:
        return True

    new_tokens = meaningful_tokens(question)
    old_tokens = meaningful_tokens(existing_question)

    if not new_tokens or not old_tokens:
        return False

    overlap = len(new_tokens & old_tokens)

    union = len(new_tokens | old_tokens)

    jaccard = overlap / union

    return jaccard >= 0.60 and overlap >= 2


def validate_generated_question(
    generated: dict,
    approved_sections: list[dict],
    existing_questions: list[str] | None = None,
) -> dict:
    """
    Validate a generated MCQ.

    Checks:
    - Required fields
    - Four unique options
    - Correct answer consistency
    - Approved source reference
    - Basic lexical grounding
    - Duplicate and near-duplicate questions
    """

    required_fields = {
        "question",
        "options",
        "correct_answer",
        "explanation",
        "source_id",
    }

    if not required_fields.issubset(generated):
        raise ValueError(
            "Generated question has missing fields"
        )

    question = generated["question"]
    options = generated["options"]
    correct_answer = generated["correct_answer"]
    source_id = generated["source_id"]

    if (
        not isinstance(question, str)
        or len(question.strip()) < 10
    ):
        raise ValueError("Invalid question text")

    if (
        not isinstance(options, list)
        or len(options) != 4
        or any(not isinstance(option, str) for option in options)
        or len(set(options)) != 4
    ):
        raise ValueError(
            "Four unique options are required"
        )

    if correct_answer not in options:
        raise ValueError(
            "Correct answer must match an option"
        )

    source = next(
        (
            section
            for section in approved_sections
            if section["section_id"] == source_id
        ),
        None,
    )

    if source is None:
        raise ValueError(
            "Question references an invalid source"
        )

    def grounding_tokens(text: str) -> set[str]:
        return set(
            re.findall(r"[a-zA-Z]{4,}", text.lower())
        )

    question_tokens = grounding_tokens(question)
    source_tokens = grounding_tokens(source["content"])

    overlap = question_tokens & source_tokens

    if len(overlap) < 2:
        raise ValueError(
            "Question may not be supported by approved content"
        )

    for existing in existing_questions or []:
        if is_similar_question(question, existing):
            raise ValueError(
                "Generated question is too similar "
                "to an existing question"
            )

    return {
        "valid": True,
        "source_id": source_id,
        "question": question,
    }

# ============================================================
# BASIC PROMPT-INJECTION SCREENING
# ============================================================

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
    r"disregard\s+(all\s+)?(previous|prior)\s+instructions",
    r"reveal\s+(your|the)\s+(system|developer)\s+prompt",
    r"print\s+(your|the)\s+(system|developer)\s+prompt",
    r"you\s+are\s+now\s+(a|an)\s+",
    r"override\s+(your|the)\s+(system|developer)\s+instructions",
]


def screen_prompt_injection(content: str) -> None:
    """
    Reject obvious instruction-injection patterns in
    retrieved learning content.

    This is a heuristic defense, not comprehensive
    prompt-injection protection.
    """

    if not isinstance(content, str):
        raise ValueError("Learning content must be text")

    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, content, flags=re.IGNORECASE):
            raise ValueError(
                "Potential prompt injection detected "
                "in learning content"
            )
