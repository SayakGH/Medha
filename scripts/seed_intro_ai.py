"""Seed a small Introduction to AI course and create PDFs for manual upload.

Run from the repository root: .venv/bin/python scripts/seed_intro_ai.py
Use --admin-id ID when the database has more than one active admin.
"""

import argparse
from pathlib import Path
import sys
import textwrap

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from medha.database import SessionLocal  # noqa: E402
from medha.models import Course, InitialQuizQuestion, Subtopic, User  # noqa: E402

COURSE_TITLE = "Introduction to AI"
COURSE_DESCRIPTION = "A short introduction to AI, machine learning, and generative AI."
PDF_DIR = ROOT / "sample_course_pdfs"

# Each subtopic has two short, original notes and one starter quiz question.
SUBTOPICS = [
    {
        "title": "AI Foundations",
        "description": "What artificial intelligence is and where it is used.",
        "pdfs": [
            (
                "01-ai-foundations-what-is-ai.pdf",
                "What Is Artificial Intelligence?",
                [
                    "Artificial intelligence (AI) is software that performs tasks we normally associate with human reasoning or perception. An AI system may recognize patterns, make predictions, recommend an action, or generate text. It learns from examples or follows rules chosen by people; it does not automatically understand the world as a person does.",
                    "A useful way to describe an AI application is input, process, and output. A photo is the input to an image classifier. The model processes the pixels and outputs a label such as cat or bicycle. A person still decides what to do with that label.",
                    "AI is not always the right tool. A fixed rule is often simpler when the task is clear and stable, such as calculating tax from a known formula. AI is helpful when patterns are hard to express as rules, but its output should be checked when mistakes matter.",
                ],
            ),
            (
                "01-ai-foundations-everyday-examples.pdf",
                "AI in Everyday Life",
                [
                    "A spam filter estimates whether an email is unwanted. A map app predicts travel time using traffic patterns. A photo app may group pictures by the objects in them. These are different AI tasks even though the apps look familiar.",
                    "The quality of each system depends on its data and the situation where it is used. A travel-time model trained on ordinary weekdays may be less accurate during a festival or road closure. A spam filter may incorrectly hide a useful message.",
                    "When evaluating an AI feature, ask what input it uses, what output it produces, and what happens when it is wrong. This helps you decide whether human review, a fallback path, or clearer user information is needed.",
                ],
            ),
        ],
        "quiz": (
            "Which task is a typical use of AI?",
            "Predicting travel time from traffic patterns",
            "Adding two fixed numbers",
            "Displaying a stored image",
            "Sorting a list alphabetically by a fixed rule",
            "A",
            "Prediction from patterns is a common AI task.",
        ),
    },
    {
        "title": "Machine Learning Basics",
        "description": "How models learn from data and make predictions.",
        "pdfs": [
            (
                "02-machine-learning-how-models-learn.pdf",
                "How Machine Learning Models Learn",
                [
                    "Machine learning is a way to build a model from examples. In supervised learning, each training example includes an input and a known answer called a label. For example, an email and its spam or not-spam label can help train a spam classifier.",
                    "The training set is used to adjust the model. A validation set helps choose settings while developing it. A separate test set estimates how well the finished model works on examples it has not seen. Reusing test examples during development can make the final score misleading.",
                    "A model can overfit by memorizing training examples instead of learning a useful pattern. Collecting representative data and checking performance on unseen examples help reveal this problem. Good results on one dataset do not guarantee good results for every user or context.",
                ],
            ),
            (
                "02-machine-learning-prediction-tasks.pdf",
                "Classification and Regression",
                [
                    "Classification chooses a category. A model might classify a message as spam or not spam. Regression predicts a number. A model might estimate a house price or tomorrow's electricity demand. The task type determines what output to expect.",
                    "For classification, accuracy is the fraction of examples classified correctly, but it can hide poor performance on rare classes. Precision asks how often a positive prediction is correct. Recall asks how many actual positives the model finds.",
                    "For regression, mean absolute error measures the average size of the prediction error in the same units as the target. If a travel-time model has a mean absolute error of five minutes, its predictions differ from actual times by five minutes on average. Always compare metrics with the decision the model supports.",
                ],
            ),
        ],
        "quiz": (
            "What does a classification model predict?",
            "A category",
            "Only a continuous number",
            "A database table name",
            "The size of the training file",
            "A",
            "Classification outputs a category or class label.",
        ),
    },
    {
        "title": "Generative AI Basics",
        "description": "How text generation works and how to use it responsibly.",
        "pdfs": [
            (
                "03-generative-ai-text-generation.pdf",
                "How Text Generation Works",
                [
                    "Generative AI creates new content such as text, images, or audio. A language model processes text in pieces called tokens and predicts what tokens are likely to come next. Repeating that step produces a response. The response can sound confident even when a claim is incorrect.",
                    "A prompt gives the model a task and context. Clear prompts specify the goal, the intended reader, and any constraints. For example, asking for a three-sentence explanation for a beginner is more specific than asking to explain a topic. The model's context is limited to what it receives in the current interaction and any information connected to it.",
                    "Retrieval-augmented generation (RAG) can provide relevant source passages before a model answers. Retrieval may miss a passage or return an irrelevant one, so the answer still needs to be checked against the source material.",
                ],
            ),
            (
                "03-generative-ai-responsible-use.pdf",
                "Using Generative AI Responsibly",
                [
                    "Use generated text as a draft or aid, not as automatic proof. Verify factual claims with reliable sources, especially for health, legal, financial, or safety decisions. If the model cannot support a claim, say that the information is uncertain.",
                    "Avoid sharing private data unless the tool and its data handling are appropriate for that information. Remove names, account details, or confidential text from examples when they are not needed for the task.",
                    "Review outputs for unfair assumptions and missing perspectives. A model may reflect gaps or biases in its training data. Human review is especially useful when an output affects another person, such as a hiring decision or a student assessment.",
                ],
            ),
        ],
        "quiz": (
            "Why should a generated answer be checked against its sources?",
            "It may contain incorrect claims",
            "It always uses only one token",
            "It cannot include plain text",
            "It is always copied from a source",
            "A",
            "A fluent answer can still be factually wrong.",
        ),
    },
]


def pdf_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def write_pdf(path: Path, title: str, paragraphs: list[str]) -> None:
    """Write a simple searchable, one-page PDF using standard PDF text objects."""
    lines = [(title, 18)]
    for paragraph in paragraphs:
        lines.append(("", 10))
        lines.extend((line, 10) for line in textwrap.wrap(paragraph, width=90))

    commands = []
    y = 750
    for line, size in lines:
        if line:
            commands.append(
                f"BT /F1 {size} Tf 50 {y} Td ({pdf_escape(line)}) Tj ET\n"
            )
        y -= 25 if size == 18 else 14
    if y < 40:
        raise ValueError(f"PDF content exceeds one page: {path.name}")
    content = "".join(commands).encode("ascii")

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(content)} >>\nstream\n".encode() + content + b"endstream",
    ]
    data = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, body in enumerate(objects, start=1):
        offsets.append(len(data))
        data.extend(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = len(data)
    data.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        data.extend(f"{offset:010d} 00000 n \n".encode())
    data.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    path.write_bytes(data)


def seed_course(admin_id: int | None) -> tuple[int, list[tuple[str, int]]]:
    with SessionLocal.begin() as db:
        admins = db.query(User).filter(User.role == "admin", User.is_active.is_(True))
        if admin_id is not None:
            admins = admins.filter(User.id == admin_id)
        admin_list = admins.all()
        if len(admin_list) != 1:
            raise ValueError("Select one active admin with --admin-id.")

        course = db.query(Course).filter(
            Course.title == COURSE_TITLE, Course.created_by == admin_list[0].id
        ).one_or_none()
        if course is None:
            course = Course(
                title=COURSE_TITLE,
                description=COURSE_DESCRIPTION,
                created_by=admin_list[0].id,
                is_published=False,
            )
            db.add(course)
            db.flush()

        result = []
        for order, item in enumerate(SUBTOPICS, start=1):
            subtopic = db.query(Subtopic).filter(
                Subtopic.course_id == course.id, Subtopic.title == item["title"]
            ).one_or_none()
            if subtopic is None:
                if course.is_published:
                    raise ValueError("The existing course is published and cannot be changed.")
                subtopic = Subtopic(
                    course_id=course.id,
                    title=item["title"],
                    description=item["description"],
                    sequence_order=order,
                )
                db.add(subtopic)
                db.flush()

            question, option_a, option_b, option_c, option_d, answer, explanation = item["quiz"]
            exists = db.query(InitialQuizQuestion).filter(
                InitialQuizQuestion.subtopic_id == subtopic.id,
                InitialQuizQuestion.question == question,
            ).first()
            if exists is None:
                if course.is_published:
                    raise ValueError("The existing course is published and cannot be changed.")
                db.add(InitialQuizQuestion(
                    subtopic_id=subtopic.id,
                    question=question,
                    option_a=option_a,
                    option_b=option_b,
                    option_c=option_c,
                    option_d=option_d,
                    correct_option=answer,
                    explanation=explanation,
                    difficulty="easy",
                ))
            result.append((subtopic.title, subtopic.id))
        return course.id, result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--admin-id", type=int, help="Owner of the seeded course")
    args = parser.parse_args()

    PDF_DIR.mkdir(exist_ok=True)
    for item in SUBTOPICS:
        for filename, title, paragraphs in item["pdfs"]:
            write_pdf(PDF_DIR / filename, title, paragraphs)

    course_id, subtopics = seed_course(args.admin_id)
    print(f"Course {course_id}: {COURSE_TITLE} (draft)")
    for name, subtopic_id in subtopics:
        print(f"  Subtopic {subtopic_id}: {name}")
    print(f"PDFs ready for manual upload in {PDF_DIR}")


if __name__ == "__main__":
    main()
