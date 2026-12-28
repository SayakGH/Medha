"""
Seed initial admin user, courses, subtopics (modules),
and initial quiz questions into medha.db.

Features:
- Automatic admin creation
- Secure password hashing
- Duplicate admin prevention
- Duplicate course prevention
- Duplicate subtopic prevention
- Duplicate quiz question prevention
- SQLite foreign key enforcement
- Transaction handling
- Configurable database path
"""

from __future__ import annotations

import argparse
import os
import sqlite3

from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from medha.models import User
from medha.security import hash_password

from seed_data import COURSES


load_dotenv()


# ==========================================
# Admin Configuration
# ==========================================

ADMIN_USERNAME = os.getenv(
    "ADMIN_USERNAME",
    "admin",
)

ADMIN_EMAIL = os.getenv(
    "ADMIN_EMAIL",
    "admin@example.com",
)


# ==========================================
# Database Path
# ==========================================

def default_db_path() -> Path:
    """
    Resolve the default SQLite database path.
    """

    database_url = os.getenv(
        "DATABASE_URL",
        "sqlite:///./medha.db",
    )

    if not database_url.startswith("sqlite:///"):
        raise RuntimeError(
            "This seed script supports SQLite databases only."
        )

    database_path = database_url.removeprefix(
        "sqlite:///"
    )

    return Path(database_path).resolve()


# ==========================================
# Create Admin User
# ==========================================

def create_admin_user(db_path: Path) -> int:
    """
    Create an admin user if no admin exists.

    Returns:
        int: Existing or newly created admin user ID.
    """

    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}"
    )

    Session = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    db = Session()

    try:

        # Check whether an admin already exists
        existing_admin = (
            db.query(User)
            .filter(User.role == "admin")
            .order_by(User.id)
            .first()
        )

        if existing_admin:

            print(
                f"[SKIP] Admin already exists: "
                f"{existing_admin.username} "
                f"(id={existing_admin.id})"
            )

            return int(existing_admin.id)

        # Check for conflicting username or email
        existing_user = (
            db.query(User)
            .filter(
                (User.username == ADMIN_USERNAME)
                | (User.email == ADMIN_EMAIL)
            )
            .first()
        )

        if existing_user:
            raise RuntimeError(
                "Cannot create admin: the configured "
                "username or email is already in use."
            )

        # Read password from environment
        admin_password = os.getenv(
            "ADMIN_PASSWORD"
        )

        if not admin_password:
            raise RuntimeError(
                "ADMIN_PASSWORD is missing. "
                "Configure it in your .env file."
            )

        # Create admin
        admin = User(
            username=ADMIN_USERNAME,
            email=ADMIN_EMAIL,
            hashed_password=hash_password(
                admin_password
            ),
            role="admin",
            is_active=True,
        )

        db.add(admin)

        db.commit()

        db.refresh(admin)

        print(
            f"[CREATED] Admin user: "
            f"{admin.username} "
            f"(id={admin.id})"
        )

        return int(admin.id)

    except Exception:

        db.rollback()

        raise

    finally:

        db.close()

        engine.dispose()


# ==========================================
# Get Existing Admin
# ==========================================

def get_admin_user_id(
    cur: sqlite3.Cursor,
) -> int:
    """
    Retrieve the first admin user ID.
    """

    row = cur.execute(
        """
        SELECT id
        FROM users
        WHERE role = 'admin'
        ORDER BY id
        LIMIT 1
        """
    ).fetchone()

    if row is None:
        raise RuntimeError(
            "No admin user found in users table."
        )

    return int(row[0])


# ==========================================
# Seed Courses and Quiz Questions
# ==========================================

def seed_database(db_path: Path) -> None:
    """
    Seed courses, subtopics, and quiz questions.

    Existing records are preserved.
    """

    db_path = db_path.resolve()

    if not db_path.exists():
        raise FileNotFoundError(
            f"Database not found at: {db_path}"
        )

    print(f"\nUsing database: {db_path}")

    conn = sqlite3.connect(
        str(db_path)
    )

    conn.execute(
        "PRAGMA foreign_keys = ON;"
    )

    created_courses = 0
    created_subtopics = 0
    created_questions = 0

    try:

        with conn:

            cur = conn.cursor()

            admin_id = get_admin_user_id(
                cur
            )

            now_str = datetime.now(
                timezone.utc
            ).strftime(
                "%Y-%m-%d %H:%M:%S.%f"
            )

            # ==================================
            # Courses
            # ==================================

            for course_data in COURSES:

                existing_course = cur.execute(
                    """
                    SELECT id
                    FROM courses
                    WHERE title = ?
                    """,
                    (
                        course_data["title"],
                    ),
                ).fetchone()

                if existing_course:

                    course_id = int(
                        existing_course[0]
                    )

                    print(
                        f"[SKIP] Course already exists: "
                        f"{course_data['title']} "
                        f"(id={course_id})"
                    )

                else:

                    cur.execute(
                        """
                        INSERT INTO courses (
                            title,
                            description,
                            created_by,
                            is_published,
                            created_at
                        )
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            course_data["title"],
                            course_data["description"],
                            admin_id,
                            0,
                            now_str,
                        ),
                    )

                    course_id = int(
                        cur.lastrowid
                    )

                    created_courses += 1

                    print(
                        f"[CREATED] Course: "
                        f"{course_data['title']} "
                        f"(id={course_id})"
                    )

                # ==================================
                # Subtopics
                # ==================================

                for seq, subtopic_data in enumerate(
                    course_data["subtopics"],
                    start=1,
                ):

                    existing_subtopic = cur.execute(
                        """
                        SELECT id
                        FROM subtopics
                        WHERE course_id = ?
                        AND title = ?
                        """,
                        (
                            course_id,
                            subtopic_data["title"],
                        ),
                    ).fetchone()

                    if existing_subtopic:

                        subtopic_id = int(
                            existing_subtopic[0]
                        )

                        print(
                            f"  [SKIP] Subtopic: "
                            f"{subtopic_data['title']}"
                        )

                    else:

                        cur.execute(
                            """
                            INSERT INTO subtopics (
                                course_id,
                                title,
                                description,
                                sequence_order
                            )
                            VALUES (?, ?, ?, ?)
                            """,
                            (
                                course_id,
                                subtopic_data["title"],
                                subtopic_data["description"],
                                seq,
                            ),
                        )

                        subtopic_id = int(
                            cur.lastrowid
                        )

                        created_subtopics += 1

                        print(
                            f"  [CREATED] Subtopic {seq}: "
                            f"{subtopic_data['title']} "
                            f"(id={subtopic_id})"
                        )

                    # ==================================
                    # Quiz Questions
                    # ==================================

                    for q in subtopic_data["questions"]:

                        existing_question = cur.execute(
                            """
                            SELECT id
                            FROM initial_quiz_questions
                            WHERE subtopic_id = ?
                            AND question = ?
                            """,
                            (
                                subtopic_id,
                                q["question"],
                            ),
                        ).fetchone()

                        if existing_question:

                            continue

                        cur.execute(
                            """
                            INSERT INTO initial_quiz_questions (
                                subtopic_id,
                                question,
                                option_a,
                                option_b,
                                option_c,
                                option_d,
                                correct_option,
                                explanation,
                                difficulty
                            )
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                subtopic_id,
                                q["question"],
                                q["option_a"],
                                q["option_b"],
                                q["option_c"],
                                q["option_d"],
                                q["correct_option"],
                                q["explanation"],
                                q["difficulty"],
                            ),
                        )

                        created_questions += 1

    finally:

        conn.close()

    # ==========================================
    # Summary
    # ==========================================

    print("\n================================")
    print("       SEEDING SUMMARY")
    print("================================")

    print(
        f"Courses created: {created_courses}"
    )

    print(
        f"Subtopics created: {created_subtopics}"
    )

    print(
        f"Quiz questions created: {created_questions}"
    )

    print("================================\n")


# ==========================================
# Main
# ==========================================

def main() -> None:

    parser = argparse.ArgumentParser(
        description=(
            "Create an admin user and seed "
            "courses, subtopics, and quiz questions."
        )
    )

    parser.add_argument(
        "--db",
        type=Path,
        default=default_db_path(),
        help="Path to the SQLite database file",
    )

    args = parser.parse_args()

    db_path = args.db.resolve()

    if not db_path.is_file():
        parser.error(
            f"Database does not exist: {db_path}. "
            "Initialize the database tables first."
        )

    print("\n================================")
    print("       MEDHA DATABASE SEED")
    print("================================\n")

    # Step 1: Create admin
    print("[1/2] Creating/checking admin user...\n")

    create_admin_user(
        db_path
    )

    # Step 2: Seed courses
    print("\n[2/2] Seeding courses and quizzes...")

    seed_database(
        db_path
    )

    print("\n================================")
    print("   DATABASE SEED COMPLETED")
    print("================================\n")


if __name__ == "__main__":
    main()