from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from medha.database import get_db
from medha.middlewares.dependencies import get_current_user

from medha.models import User
from medha.models.course import Course
from medha.models.subtopic import Subtopic
from medha.models.practice import PracticeSession, PracticeQuestion

from medha.schemas.practice import (
    TopicsRequest,
    PracticeStartRequest,
    AnswerRequest,
    PracticeStart,
    QuestionPublic,
    AnswerResult,
    PracticeReport,
)

from medha.services.progress_service import baseline, metrics
from medha.workflow.agentic_workflow.graph import graph as agentic_graph


router = APIRouter(tags=["Adaptive Practice"])


# =====================================================
# COMMON VALIDATION HELPERS
# =====================================================

def learner(user):
    if user.role != "learner":
        raise HTTPException(
            status_code=403,
            detail="Learner access required",
        )


def course_or_404(db, course_id):
    course = (
        db.query(Course)
        .filter(
            Course.id == course_id,
            Course.is_published.is_(True),
        )
        .first()
    )

    if course is None:
        raise HTTPException(
            status_code=404,
            detail="Published course not found",
        )

    return course


def session_or_404(db, session_id, user):
    session = (
        db.query(PracticeSession)
        .filter_by(
            id=session_id,
            learner_id=user.id,
        )
        .first()
    )

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Practice session not found",
        )

    return session


def valid_topics(db, course_id, ids):
    ids = list(dict.fromkeys(ids))

    if not ids:
        raise HTTPException(
            status_code=422,
            detail="Select at least one subtopic",
        )

    found = (
        db.query(Subtopic)
        .filter(
            Subtopic.course_id == course_id,
            Subtopic.id.in_(ids),
        )
        .count()
    )

    if found != len(ids):
        raise HTTPException(
            status_code=422,
            detail="All topics must belong to this course",
        )

    return ids


def finish_session(db, session):
    """Mark a practice session as finished."""

    if session.status == "active":
        session.status = "finished"
        session.finished_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(session)


def answered_count_for_session(db, session_id):
    """Count persisted answers, not just agent response values."""

    return (
        db.query(PracticeQuestion)
        .filter(
            PracticeQuestion.session_id == session_id,
            PracticeQuestion.answered_at.isnot(None),
        )
        .count()
    )


def invoke_agentic_workflow(
    *,
    action: str,
    user: User,
    session: PracticeSession,
    question_id: int | None = None,
    selected_answer: str | None = None,
) -> dict:
    """
    Invoke the LangGraph Supervisor using MEDHA identifiers.

    Each practice session has its own checkpoint thread.
    """

    state = {
        "action": action,
        "learner_id": user.id,
        "course_id": session.course_id,
        "session_id": session.id,
        "selected_topic_ids": session.topic_ids,
        "current_difficulty": session.current_difficulty,
    }

    if question_id is not None:
        state["question_id"] = question_id

    if selected_answer is not None:
        state["selected_answer"] = selected_answer

    try:
        result = agentic_graph.invoke(
            state,
            config={
                "configurable": {
                    "thread_id": f"practice-{user.id}-{session.id}",
                }
            },
        )

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Adaptive practice temporarily unavailable",
        ) from exc

    response = result.get("final_response") or {}

    if response.get("error"):
        raise HTTPException(
            status_code=503,
            detail="Adaptive practice could not complete this request",
        )

    return response


# =====================================================
# PRACTICE RECOMMENDATIONS
# =====================================================

@router.get("/courses/{course_id}/practice/recommendations")
def recommendations(
    course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    learner(user)
    course_or_404(db, course_id)

    original = baseline(db, user.id, course_id)

    if not original:
        raise HTTPException(
            status_code=409,
            detail="Complete the initial assessment first",
        )

    current = {
        item["subtopic_id"]: item
        for item in metrics(db, user.id, course_id)
    }

    suggested = []

    for topic_id, initial_accuracy in original.items():
        practice_accuracy = current.get(
            topic_id, {}
        ).get("practice_accuracy")

        accuracy = (
            practice_accuracy
            if practice_accuracy is not None
            else initial_accuracy
        )

        if accuracy is None or accuracy < 80:
            suggested.append(topic_id)

    return {
        "course_id": course_id,
        "suggested_topic_ids": suggested,
        "baseline": original,
    }


# =====================================================
# START ADAPTIVE PRACTICE
# =====================================================

@router.post(
    "/courses/{course_id}/practice/start",
    response_model=PracticeStart,
)
def start(
    course_id: int,
    payload: PracticeStartRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    learner(user)
    course_or_404(db, course_id)

    if not baseline(db, user.id, course_id):
        raise HTTPException(
            status_code=409,
            detail="Complete the initial assessment first",
        )

    topics = valid_topics(
        db,
        course_id,
        payload.topic_ids,
    )

    session = PracticeSession(
        learner_id=user.id,
        course_id=course_id,
        topic_ids=topics,
        question_count=payload.question_count,
    )

    db.add(session)
    db.commit()
    db.refresh(session)

    return PracticeStart(
        session_id=session.id,
        status=session.status,
        topic_ids=session.topic_ids,
        question_count=session.question_count,
    )


# =====================================================
# UPDATE SELECTED TOPICS
# =====================================================

@router.patch(
    "/practice/{session_id}/topics",
    response_model=PracticeStart,
)
def update_topics(
    session_id: str,
    payload: TopicsRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    learner(user)

    session = session_or_404(
        db,
        session_id,
        user,
    )

    if session.status != "active":
        raise HTTPException(
            status_code=409,
            detail="Session is finished",
        )

    session.topic_ids = valid_topics(
        db,
        session.course_id,
        payload.topic_ids,
    )

    db.commit()
    db.refresh(session)

    return PracticeStart(
        session_id=session.id,
        status=session.status,
        topic_ids=session.topic_ids,
        question_count=session.question_count,
    )


# =====================================================
# GET NEXT QUESTION THROUGH LANGGRAPH
# =====================================================

@router.get(
    "/practice/{session_id}/question",
    response_model=QuestionPublic,
)
def get_question(
    session_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    learner(user)

    session = session_or_404(
        db,
        session_id,
        user,
    )

    if session.status != "active":
        raise HTTPException(
            status_code=409,
            detail="Session is finished",
        )

    questions = (
        db.query(PracticeQuestion)
        .filter_by(session_id=session.id)
        .order_by(PracticeQuestion.position)
        .all()
    )

    # Preserve an existing unanswered question.
    if questions and questions[-1].answered_at is None:
        q = questions[-1]

        if q.position > session.question_count:
            raise HTTPException(
                status_code=409,
                detail="Question limit reached",
            )

    else:
        # Do not invoke the LLM after the question limit.
        if len(questions) >= session.question_count:
            if answered_count_for_session(
                db, session.id
            ) >= session.question_count:
                finish_session(db, session)

            raise HTTPException(
                status_code=409,
                detail="Question limit reached. View your practice report.",
            )

        position = len(questions) + 1

        response = invoke_agentic_workflow(
            action="adaptive_next",
            user=user,
            session=session,
        )

        generated = response.get("current_question")

        if not generated:
            raise HTTPException(
                status_code=503,
                detail="No practice question available",
            )

        subtopic_id = generated["subtopic_id"]

        if subtopic_id not in session.topic_ids:
            raise HTTPException(
                status_code=503,
                detail="Generated question has an invalid subtopic",
            )

        q = PracticeQuestion(
            session_id=session.id,
            position=position,
            subtopic_id=subtopic_id,
            difficulty=generated["difficulty"],
            question=generated["question"],
            options={
                key: generated[f"option_{key.lower()}"]
                for key in "ABCD"
            },
            correct_option=generated["correct_option"],
            explanation=generated.get("explanation", ""),
        )

        db.add(q)
        db.commit()
        db.refresh(q)

    return QuestionPublic(
        id=q.id,
        position=q.position,
        subtopic_id=q.subtopic_id,
        difficulty=q.difficulty,
        question=q.question,
        options=q.options,
    )


# =====================================================
# ANSWER QUESTION THROUGH ANALYST AGENT
# =====================================================

@router.post(
    "/practice/{session_id}/answer",
    response_model=AnswerResult,
)
def answer(
    session_id: str,
    payload: AnswerRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    learner(user)

    session = session_or_404(
        db,
        session_id,
        user,
    )

    if session.status != "active":
        raise HTTPException(
            status_code=409,
            detail="Session is finished",
        )

    question = (
        db.query(PracticeQuestion)
        .filter_by(
            id=payload.question_id,
            session_id=session.id,
        )
        .first()
    )

    if question is None:
        raise HTTPException(
            status_code=404,
            detail="Question not found",
        )

    if question.answered_at is not None:
        raise HTTPException(
            status_code=409,
            detail="Question already answered",
        )

    latest = (
        db.query(PracticeQuestion)
        .filter_by(session_id=session.id)
        .order_by(PracticeQuestion.position.desc())
        .first()
    )

    if latest is None or latest.id != question.id:
        raise HTTPException(
            status_code=409,
            detail="Answer the current question",
        )

    if question.position > session.question_count:
        raise HTTPException(
            status_code=409,
            detail="Question limit reached",
        )

    # LangGraph routes this action to Analyst & Revision.
    response = invoke_agentic_workflow(
        action="adaptive_answer",
        user=user,
        session=session,
        question_id=payload.question_id,
        selected_answer=payload.selected_option,
    )

    evaluation = response.get("evaluation_result")

    if not evaluation:
        raise HTTPException(
            status_code=503,
            detail="Answer evaluation unavailable",
        )

    # Analyst commits through a separate database session.
    # End this route's read transaction so the next query
    # observes the Analyst's committed answer.
    db.rollback()
    db.expire_all()

    persisted_question = (
        db.query(PracticeQuestion)
        .filter_by(
            id=payload.question_id,
            session_id=session.id,
        )
        .first()
    )

    if (
        persisted_question is None
        or persisted_question.answered_at is None
    ):
        raise HTTPException(
            status_code=503,
            detail="Answer could not be confirmed. Please refresh.",
        )

    count = answered_count_for_session(db, session.id)

    finished = count >= session.question_count

    if finished:
        finish_session(db, session)

    return AnswerResult(
        correct=bool(persisted_question.is_correct),
        explanation=evaluation["explanation"],
        next_difficulty=evaluation["next_difficulty"],
        answered_count=count,
        question_count=session.question_count,
        session_finished=finished,
    )


# =====================================================
# FINISH PRACTICE
# =====================================================

@router.post(
    "/practice/{session_id}/finish",
    response_model=PracticeReport,
)
def finish(
    session_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    learner(user)

    session = session_or_404(
        db,
        session_id,
        user,
    )

    finish_session(db, session)

    return report(session_id, db, user)


# =====================================================
# PRACTICE REPORT
# =====================================================

@router.get(
    "/practice/{session_id}/report",
    response_model=PracticeReport,
)
def report(
    session_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    learner(user)

    session = session_or_404(
        db,
        session_id,
        user,
    )

    questions = (
        db.query(PracticeQuestion)
        .filter(
            PracticeQuestion.session_id == session.id,
            PracticeQuestion.answered_at.isnot(None),
        )
        .all()
    )

    count = len(questions)

    correct = sum(
        question.is_correct is True
        for question in questions
    )

    total_questions = session.question_count

    unattempted = max(total_questions - count, 0)

    incorrect = count - correct

    completion_percentage = (
        round(count / total_questions * 100, 2)
        if total_questions > 0
        else 0.0
    )

    finished_early = (
        session.status == "finished"
        and count < total_questions
    )

    return PracticeReport(
        session_id=session.id,
        status=session.status,
        total_questions=total_questions,
        total_answered=count,
        unattempted=unattempted,
        correct=correct,
        incorrect=incorrect,
        accuracy=(
            round(correct / count * 100, 2)
            if count
            else None
        ),
        completion_percentage=completion_percentage,
        finished_early=finished_early,
        topics=metrics(
            db,
            user.id,
            session.course_id,
            session.id,
        ),
    )


# =====================================================
# PRACTICE HISTORY
# =====================================================

@router.get("/courses/{course_id}/practice/history")
def history(
    course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    learner(user)
    course_or_404(db, course_id)

    sessions = (
        db.query(PracticeSession)
        .filter_by(
            course_id=course_id,
            learner_id=user.id,
        )
        .order_by(PracticeSession.created_at.desc())
        .all()
    )

    return [
        {
            "session_id": session.id,
            "status": session.status,
            "topic_ids": session.topic_ids,
            "question_count": session.question_count,
            "created_at": session.created_at,
        }
        for session in sessions
    ]


# =====================================================
# LEARNER PROGRESS
# =====================================================

@router.get("/courses/{course_id}/progress")
def progress(
    course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    learner(user)
    course_or_404(db, course_id)

    return {
        "course_id": course_id,
        "topics": metrics(
            db,
            user.id,
            course_id,
        ),
    }
