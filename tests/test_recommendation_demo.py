import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from pprint import pprint

from dotenv import load_dotenv

load_dotenv()

# Use a separate temporary database for testing.
with tempfile.TemporaryDirectory() as temp_dir:

    os.environ["DATABASE_URL"] = (
        f"sqlite:///{Path(temp_dir, 'test.db').as_posix()}"
    )

    from medha.database import Base, engine, SessionLocal
    from medha import models
    from medha.models import User, Course, Subtopic, Document
    from medha.models.assessment import InitialQuizAttempt, InitialQuizAnswer
    from medha.models.initial_quiz import InitialQuizQuestion

    from medha_mcp.tools.progress_tools import get_learner_progress
    from medha_mcp.tools.recommendation_tools import recommend_next_topic

    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:

        # 1. Create admin and learner.
        admin = User(
            username="test_admin",
            email="test_admin@example.com",
            hashed_password="synthetic_test_only",
            role="admin",
            is_active=True
        )

        learner = User(
            username="test_learner",
            email="test_learner@example.com",
            hashed_password="synthetic_test_only",
            role="learner",
            is_active=True
        )

        db.add_all([admin, learner])
        db.flush()

        # 2. Create a course.
        course = Course(
            title="Python Programming",
            description="Synthetic Python course",
            created_by=admin.id,
            is_published=True
        )

        db.add(course)
        db.flush()

        # 3. Create subtopics.
        topics = []

        for order, title in enumerate(
            ["Python Basics", "Functions", "OOP"], start=1
        ):
            topic = Subtopic(
                course_id=course.id,
                title=title,
                description=f"Introduction to {title}",
                sequence_order=order
            )

            db.add(topic)
            topics.append(topic)

        db.flush()

        # 4. Create synthetic document metadata.
        for topic in topics:
            db.add(
                Document(
                    subtopic_id=topic.id,
                    filename=f"{topic.title}.txt",
                    storage_path=f"synthetic/{topic.id}/notes.txt",
                    content_type="text/plain",
                    uploaded_by=admin.id
                )
            )

        answers_by_topic = [
            [True, True],
            [False, False],
            [True, False]
        ]

        attempt = InitialQuizAttempt(
            learner_id=learner.id,
            course_id=course.id,
            status="submitted",
            submitted_at=datetime.now(timezone.utc)
        )

        db.add(attempt)
        db.flush()

        for topic, results in zip(topics, answers_by_topic):

            for number, is_correct in enumerate(results, start=1):

                question = InitialQuizQuestion(
                    subtopic_id=topic.id,
                    question=f"{topic.title} question {number}",
                    option_a="Correct option",
                    option_b="Incorrect option",
                    option_c="Another option",
                    option_d="Final option",
                    correct_option="A",
                    difficulty="easy"
                )

                db.add(question)
                db.flush()

                db.add(
                    InitialQuizAnswer(
                        attempt_id=attempt.id,
                        question_id=question.id,
                        subtopic_id=topic.id,
                        question_snapshot={
                            "question": question.question,
                            "correct_option": "A",
                            "subtopic_title": topic.title
                        },
                        selected_option="A" if is_correct else "B",
                        is_correct=is_correct
                    )
                )

        db.commit()

        course_id = course.id
        learner_id = learner.id

    # 6. Retrieve the assessment report.
    report = get_learner_progress(course_id, learner_id)

    print("\n=== LEARNER PERFORMANCE ===")

    for topic in report["subtopic_performance"]:
        print(
            f"{topic['subtopic_title']}: "
            f"{topic['accuracy']}% "
            f"({topic['classification']})"
        )

    # 7. Test the MCP recommendation function.
    print("\n=== RECOMMENDED NEXT TOPIC ===")

    recommendation = recommend_next_topic(course_id, learner_id)
    engine.dispose()
    pprint(recommendation, sort_dicts=False)