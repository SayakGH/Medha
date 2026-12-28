import os
from dotenv import load_dotenv
import pprint
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq

from medha_mcp.schemas.practice import PracticeQuiz

load_dotenv()


def generate_practice_questions(
    subtopic: str,
    difficulty: str = "easy",
    count: int = 3
) -> dict:
    """
    Generate original multiple-choice practice questions for a learning subtopic.

    Use this tool when a MEDHA learner explicitly requests practice questions,
    MCQs, exercises, or a short quiz on a particular learning topic.

    This tool generates independent practice questions using an LLM.
    Gemini is the primary model, with Groq as the fallback if generation
    fails or the generated output does not satisfy validation.


    Args:
        subtopic (str):
            Name of the learning topic for which questions should
            be generated, such as "Python Functions" or "OOP".

            Provide the actual topic name, not its database ID.

        difficulty (str):
            Difficulty level of the generated questions.
            Allowed values: "easy", "medium", "hard".
            Defaults to "easy" if the learner does not specify one.

        count (int):
            Number of questions to generate.
            Allowed range: 1 to 10.
            Defaults to 3 if the learner does not specify a count.

    Returns:
        dict:
            A validated dictionary containing a "questions" list.

            Each question contains:
            - question: The multiple-choice question.
            - option_a: First answer option.
            - option_b: Second answer option.
            - option_c: Third answer option.
            - option_d: Fourth answer option.
            - correct_option: Correct option (A, B, C, or D).
            - explanation: Explanation of the correct answer.

            Returns an error dictionary if the input is invalid
            or both LLM providers fail to generate valid questions.
    """


    if not subtopic.strip():
        return {"error": "Subtopic is required"}

    if difficulty not in ("easy", "medium", "hard") or not 1 <= count <= 10:
        return {"error": "Invalid difficulty or question count"}

    prompt = (
        f"Generate exactly {count} original {difficulty}-level "
        f"multiple-choice questions on {subtopic}. "
        "Each question must have four options, one correct answer "
        "and a short explanation."
    )

    try:
        llm = ChatGoogleGenerativeAI(
            model=os.getenv("GEMINI_MODEL"),
            google_api_key=os.getenv("GEMINI_API_KEY"),
            max_retries=0
        )

        quiz = llm.with_structured_output(
            PracticeQuiz,
            method="json_schema"
        ).invoke(prompt)

        if len(quiz.questions) != count:
            raise ValueError("Incorrect question count")

    except Exception:
        try:
            llm = ChatGroq(
                model=os.getenv("GROQ_MODEL"),
                api_key=os.getenv("GROQ_API_KEY"),
                max_retries=0
            )

            quiz = llm.with_structured_output(
                PracticeQuiz,
                method="function_calling"
            ).invoke(prompt)

            if len(quiz.questions) != count:
                raise ValueError("Incorrect question count")

        except Exception:
            return {"error": "Question generation failed"}

    return quiz.model_dump()