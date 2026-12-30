from typing import TypedDict, Literal, NotRequired, Any

Difficulty = Literal["easy", "medium", "hard"]

AgentAction = Literal[
    "generate_quiz",
    "analyze_results",
    "analyze_and_generate",
    "adaptive_next",
    "adaptive_answer"
]


class LearningState(TypedDict):

    # -------------------------------------------------
    # Authenticated MEDHA context
    # -------------------------------------------------

    learner_id: int
    course_id: int

    # -------------------------------------------------
    # Supervisor routing
    # -------------------------------------------------

    action: AgentAction

    next_agent: NotRequired[
        Literal[
            "quiz_generator",
            "analyst_revision",
            "end"
        ]
    ]

    # -------------------------------------------------
    # Course and subtopic context
    # -------------------------------------------------

    subtopic_id: NotRequired[int]

    selected_topic_ids: NotRequired[list[int]]

    # Retained for compatibility with existing agents
    topic: NotRequired[str]

    difficulty: NotRequired[Difficulty]

    # -------------------------------------------------
    # Quiz generation
    # -------------------------------------------------

    question_count: NotRequired[int]

    quiz_id: NotRequired[str]

    generated_questions: NotRequired[
        list[dict[str, Any]]
    ]

    # -------------------------------------------------
    # Analysis and revision
    # -------------------------------------------------

    quiz_results: NotRequired[
        dict[str, Any]
    ]

    weak_topics: NotRequired[
        list[str]
    ]

    revision_plan: NotRequired[
        list[dict[str, Any]]
    ]

    # -------------------------------------------------
    # Adaptive practice session
    # -------------------------------------------------

    session_id: NotRequired[str]

    current_difficulty: NotRequired[Difficulty]

    current_question: NotRequired[
        dict[str, Any]
    ]

    question_id: NotRequired[int]

    selected_answer: NotRequired[
        Literal["A", "B", "C", "D"]
    ]

    evaluation_result: NotRequired[
        dict[str, Any]
    ]


    # -------------------------------------------------
    # Final response
    # -------------------------------------------------

    final_response: NotRequired[
        dict[str, Any]
    ]

    error: NotRequired[str]
