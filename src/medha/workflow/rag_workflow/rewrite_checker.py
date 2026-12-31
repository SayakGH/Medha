import re
import unicodedata


CONTEXT_PATTERNS = {
    # Pronouns referring to previous context
    "references": [
        r"\b(it|its|this|that|these|those|they|them|their)\b",
        r"\b(the former|the latter|the same)\b",
        r"\b(this one|that one|those ones)\b",
        r"\b(the above|the previous|the earlier)\b",
    ],

    # Requests for additional explanation
    "elaboration": [
        r"^(explain|describe|elaborate|clarify|expand|simplify)\b"
        r"\s*(more|further|again|in detail|in depth)?[\s?.!]*$",

        r"\b(explain more|explain further|explain in detail)\b",
        r"\b(elaborate on|expand on|go deeper|go into detail)\b",
        r"\b(tell me more|provide more details)\b",
        r"\b(can you explain|could you explain)[\s?.!]*$",
        r"^(in detail|more details|more information)\b",
    ],

    # Requests for examples
    "examples": [
        r"^(give|show|provide)\s+(me\s+)?"
        r"(an?\s+|some\s+|more\s+)?examples?[\s?.!]*$",

        r"^(examples?|more examples|another example)\b",
        r"^(with|using)\s+(an?\s+)?examples?[\s?.!]*$",
        r"\b(real.world example|practical example)\b[\s?.!]*$",
    ],

    # Comparison and alternatives
    "comparison": [
        r"\b(better than this|better than that)\b",
        r"\b(compare them|compare both|difference between them)\b",
        r"\b(which one|which is better|which is best)\b",
        r"^(any alternatives|another method|another approach)\b",
        r"^(what|how) about\b",
        r"^(advantages|disadvantages|pros and cons)\b[\s?.!]*$",
    ],

    # Continuation of conversation
    "continuation": [
        r"^(and|but|also|then|so)\b",
        r"^(continue|proceed|go on|carry on)\b",
        r"^(what next|what now|next step|next part)\b",
        r"^(what else|anything else|something else)\b",
        r"\b(as mentioned|as discussed|as explained)\b",
    ],

    # Short incomplete questions
    "incomplete_questions": [
        r"^(why|how|what|when|where|which|who)[\s?.!]*$",
        r"^(why|how|what)\s+(exactly|so|though)[\s?.!]*$",
        r"^(is|was|does|can|could|would|should)\s+"
        r"(it|that|this|there|they)\b",
        r"^(really|seriously|are you sure)[\s?.!]*$",
    ],

    # Technical and implementation follow-ups
    "implementation": [
        r"^(how to|how do i|how can i)\s+"
        r"(implement|use|build|create|configure|apply|fix)\s*[\s?.!]*$",

        r"^(give|show|provide|write)\s+(me\s+)?"
        r"(the\s+|some\s+|full\s+)?code[\s?.!]*$",

        r"^(implement|optimize|improve|update|modify|fix)\s*[\s?.!]*$",
        r"\b(above code|previous code|same code|existing code)\b",
        r"^(time complexity|space complexity|complexity)[\s?.!]*$",
        r"^(alternative implementation|another implementation)\b",
    ],

    # Formatting and transformation requests
    "transformation": [
        r"^(summarize|shorten|simplify|rewrite|rephrase)\s*[\s?.!]*$",
        r"^(make|keep)\s+(it\s+)?"
        r"(shorter|simpler|better|longer|concise|detailed)\b",

        r"^(in|as)\s+(a\s+)?"
        r"(table|diagram|flowchart|paragraph|bullet points)\b",

        r"^(step.by.step|stepwise|in simple words)[\s?.!]*$",
        r"^(with code|without code|with examples)\b",
    ],

    # Educational follow-up questions
    "educational": [
        r"^(definition|meaning|purpose|importance)[\s?.!]*$",
        r"^(use cases|applications|benefits|limitations)[\s?.!]*$",
        r"^(types|features|components|characteristics)[\s?.!]*$",
        r"^(formula|equation|derivation)[\s?.!]*$",
        r"^(how does|why does|where is)\s+(it|this|that)\b",
        r"\b(in the previous example|in the previous answer)\b",
    ],

    # Explicit references to conversation history
    "history": [
        r"\b(previous question|previous answer|last question)\b",
        r"\b(last answer|earlier response|above explanation)\b",
        r"\b(you said|you mentioned|you explained)\b",
        r"\b(we discussed|we talked about)\b",
        r"\b(first point|second point|third point|last point)\b",
        r"\b(point|step|example|option)\s+\d+\b",
    ],
}


# Compile once at application startup
COMPILED_PATTERNS = {
    category: tuple(
        re.compile(pattern, re.IGNORECASE)
        for pattern in patterns
    )
    for category, patterns in CONTEXT_PATTERNS.items()
}


def normalize_query(query: str) -> str:
    """Normalize text before classification."""

    query = unicodedata.normalize("NFKC", query)
    query = query.casefold().strip()
    query = re.sub(r"\s+", " ", query)

    return query


def needs_contextualization(query: str) -> bool:
    """Detect potentially context-dependent queries."""

    query = normalize_query(query)

    if not query:
        return False

    for patterns in COMPILED_PATTERNS.values():
        if any(pattern.search(query) for pattern in patterns):
            return True

    return False