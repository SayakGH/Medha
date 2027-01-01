"""Shared setup, seeding, LLM judge, and reporting helpers for MEDHA evaluations."""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
EVAL_DIR = Path(__file__).resolve().parent
DATASETS_DIR = EVAL_DIR / "datasets"
REPORTS_DIR = EVAL_DIR / "reports"
EVAL_STATE_DIR = EVAL_DIR / ".eval_state"


def configure_isolated_env(*, disable_redis: bool = True) -> None:
    """Keep eval databases and vector stores separate from your dev data.

    Must run BEFORE importing `medha.*` because `medha.config.settings`
    reads these environment variables on first import.
    """
    src_dir = str(ROOT_DIR / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)

    uploads_dir = EVAL_STATE_DIR / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)

    os.environ["DATABASE_URL"] = f"sqlite:///{(EVAL_STATE_DIR / 'eval.db').as_posix()}"
    os.environ["UPLOAD_DIR"] = str(uploads_dir)
    os.environ["CHROMA_PERSIST_DIR"] = str(EVAL_STATE_DIR / "eval_chroma")
    os.environ["CHAT_CHECKPOINT_DB_PATH"] = str(EVAL_STATE_DIR / "eval_chat_checkpoints.db")
    os.environ["AGENTIC_CHECKPOINT_DB_PATH"] = str(EVAL_STATE_DIR / "eval_agentic_checkpoints.db")
    os.environ.setdefault("SECRET_KEY", "medha-eval-secret-key-minimum-32-bytes-long")

    # Bypass Redis so offline evals measure real retrieval instead of cached hits.
    if disable_redis:
        from medha.database import redis_cache

        def _noop_init(self, scope: str | None = None) -> None:
            self.client = None
            self.scope = scope or "eval"

        redis_cache.RedisCache.__init__ = _noop_init  # type: ignore[method-assign]
        redis_cache.RedisCache.get = lambda self, namespace, data: None  # type: ignore[method-assign]
        redis_cache.RedisCache.set = lambda self, namespace, data, value: None  # type: ignore[method-assign]


def _get_or_create_user(db: Any, username: str, email: str, role: str) -> Any:
    from medha.models import User
    from medha.security.password import hash_password

    user = db.query(User).filter(User.email == email).one_or_none()
    if user is None:
        user = User(
            username=username,
            email=email,
            hashed_password=hash_password("EvalPassword123!"),
            role=role,
            is_active=True,
        )
        db.add(user)
        db.flush()
    return user


def _get_or_create_course(db: Any, title: str, description: str, admin_id: int) -> Any:
    from medha.models import Course

    course = db.query(Course).filter(Course.title == title).one_or_none()
    if course is None:
        course = Course(
            title=title,
            description=description,
            created_by=admin_id,
            is_published=True,
        )
        db.add(course)
        db.flush()
    return course


def _seed_subtopic_content(
    db: Any,
    course_id: int,
    order: int,
    item: dict[str, Any],
    admin_id: int,
    pdf_dir: Path,
    upload_root: Path,
) -> tuple[Any, list[int]]:
    """Create a subtopic, its starter quiz question, and register its PDFs."""
    from medha.models import Document, InitialQuizQuestion, Subtopic

    subtopic = (
        db.query(Subtopic)
        .filter(Subtopic.course_id == course_id, Subtopic.title == item["title"])
        .one_or_none()
    )
    if subtopic is None:
        subtopic = Subtopic(
            course_id=course_id,
            title=item["title"],
            description=item["description"],
            sequence_order=order,
        )
        db.add(subtopic)
        db.flush()

    # Add starter quiz question (used as fallback if adaptive generation falls back)
    q_text, opt_a, opt_b, opt_c, opt_d, ans, exp = item["quiz"]
    has_quiz = (
        db.query(InitialQuizQuestion)
        .filter(InitialQuizQuestion.subtopic_id == subtopic.id, InitialQuizQuestion.question == q_text)
        .first()
    )
    if not has_quiz:
        db.add(
            InitialQuizQuestion(
                subtopic_id=subtopic.id,
                question=q_text,
                option_a=opt_a,
                option_b=opt_b,
                option_c=opt_c,
                option_d=opt_d,
                correct_option=ans,
                explanation=exp,
                difficulty="easy",
            )
        )

    # Copy PDFs into the isolated upload folder and queue any un-ingested ones
    (upload_root / str(subtopic.id)).mkdir(parents=True, exist_ok=True)
    pending_doc_ids: list[int] = []

    for filename, _, _ in item["pdfs"]:
        src_pdf = pdf_dir / filename
        if not src_pdf.exists():
            raise FileNotFoundError(f"Missing sample PDF: {src_pdf}")

        rel_path = f"{subtopic.id}/{filename}"
        dest_pdf = upload_root / rel_path
        if not dest_pdf.exists():
            shutil.copy2(src_pdf, dest_pdf)

        doc = (
            db.query(Document)
            .filter(Document.subtopic_id == subtopic.id, Document.filename == filename)
            .one_or_none()
        )
        if doc is None:
            doc = Document(
                subtopic_id=subtopic.id,
                filename=filename,
                storage_path=rel_path,
                content_type="application/pdf",
                uploaded_by=admin_id,
                ingestion_status="pending",
            )
            db.add(doc)
            db.flush()
        if doc.ingestion_status != "completed":
            pending_doc_ids.append(doc.id)

    return subtopic, pending_doc_ids


def seed_eval_environment(*, reset_state: bool = False) -> dict[str, Any]:
    """Seed the isolated 'Introduction to AI' course and ingest its 6 PDFs."""
    if reset_state and EVAL_STATE_DIR.exists():
        shutil.rmtree(EVAL_STATE_DIR, ignore_errors=True)
        (EVAL_STATE_DIR / "uploads").mkdir(parents=True, exist_ok=True)

    from medha.database import Base, SessionLocal, engine
    from medha.services.ingestion_service import ingest_document

    sys.path.insert(0, str(ROOT_DIR / "scripts"))
    from seed_intro_ai import COURSE_DESCRIPTION, COURSE_TITLE, PDF_DIR, SUBTOPICS  # type: ignore

    Base.metadata.create_all(bind=engine)
    upload_root = EVAL_STATE_DIR / "uploads"

    with SessionLocal() as db:
        admin = _get_or_create_user(db, "eval_admin", "eval_admin@medha.local", "admin")
        learner = _get_or_create_user(db, "eval_learner", "eval_learner@medha.local", "learner")
        course = _get_or_create_course(db, COURSE_TITLE, COURSE_DESCRIPTION, admin.id)

        subtopic_map: dict[str, int] = {}
        doc_ids_to_ingest: list[int] = []

        for order, item in enumerate(SUBTOPICS, start=1):
            subtopic, pending_ids = _seed_subtopic_content(
                db, course.id, order, item, admin.id, PDF_DIR, upload_root
            )
            subtopic_map[subtopic.title] = subtopic.id
            doc_ids_to_ingest.extend(pending_ids)

        db.commit()
        ids = {"admin_id": admin.id, "learner_id": learner.id, "course_id": course.id}

    for doc_id in doc_ids_to_ingest:
        ingest_document(doc_id)

    return {**ids, "subtopic_map": subtopic_map, "ingested_count": len(doc_ids_to_ingest)}


def judge_json(prompt: str) -> dict[str, Any]:
    """Ask MEDHA's configured Gemini/Groq model to grade an output and return JSON."""
    from langchain_core.messages import HumanMessage, SystemMessage
    from medha.services.llm_service import invoke_llm
    from medha.workflow.rag_workflow.nodes import extract_text

    response = invoke_llm([
        SystemMessage(content="You are a strict evaluation judge. Return ONLY valid JSON."),
        HumanMessage(content=prompt),
    ])
    raw = extract_text(response.content).strip()

    # Strip ```json ... ``` fences if the model included them
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if not match:
        raise ValueError(f"Judge did not return valid JSON: {raw[:200]}")
    return json.loads(match.group(0))


def write_reports(prefix: str, payload: dict[str, Any], markdown: str) -> tuple[Path, Path]:
    """Save timestamped and *_latest JSON/Markdown reports in evaluation/reports/."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    json_path = REPORTS_DIR / f"{prefix}_{ts}.json"
    md_path = REPORTS_DIR / f"{prefix}_{ts}.md"

    json_text = json.dumps(payload, indent=2)
    json_path.write_text(json_text, encoding="utf-8")
    md_path.write_text(markdown, encoding="utf-8")
    (REPORTS_DIR / f"{prefix}_latest.json").write_text(json_text, encoding="utf-8")
    (REPORTS_DIR / f"{prefix}_latest.md").write_text(markdown, encoding="utf-8")
    return json_path, md_path
