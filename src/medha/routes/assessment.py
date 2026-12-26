from datetime import datetime, timezone

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status
)

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from medha.database import get_db

from medha.middlewares.dependencies import (
    get_current_user,
    require_admin
)

from medha.models import User
from medha.models.course import Course
from medha.models.subtopic import Subtopic
from medha.models.initial_quiz import InitialQuizQuestion

from medha.models.assessment import (
    InitialQuizAttempt,
    InitialQuizAnswer
)

from medha.schemas.assessment import (
    AssessmentStartResponse,
    AssessmentSubmitRequest,
    AssessmentReport
)

from medha.services.assessment_service import (
    generate_assessment_report
)


router = APIRouter()


def require_learner(current_user):
    if current_user.role != "learner":
        raise HTTPException(
            status_code=403,
            detail="Learner access required"
        )


def get_attempt(db, learner_id, course_id):

    return (
        db.query(InitialQuizAttempt)
        .options(
            selectinload(InitialQuizAttempt.answers)
        )
        .filter(
            InitialQuizAttempt.learner_id == learner_id,
            InitialQuizAttempt.course_id == course_id
        )
        .first()
    )


def build_start_response(attempt):

    questions = []

    for answer in attempt.answers:

        snapshot = answer.question_snapshot

        questions.append({
            "id": answer.question_id,
            "subtopic_id": answer.subtopic_id,
            "question": snapshot["question"],
            "option_a": snapshot["option_a"],
            "option_b": snapshot["option_b"],
            "option_c": snapshot["option_c"],
            "option_d": snapshot["option_d"]
        })

    return AssessmentStartResponse(
        attempt_id=attempt.id,
        course_id=attempt.course_id,
        status=attempt.status,
        total_questions=len(questions),
        questions=questions
    )

@router.post(
"/courses/{course_id}/assessment/start",
response_model=AssessmentStartResponse
)
def start_assessment(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    require_learner(current_user)

    course = db.query(Course).filter(
        Course.id == course_id,
        Course.is_published.is_(True)
    ).first()

    if course is None:
        raise HTTPException(
            status_code=404,
            detail="Published course not found"
        )

    existing_attempt = get_attempt(
        db,
        current_user.id,
        course_id
    )

    if existing_attempt:

        if existing_attempt.status == "submitted":
            raise HTTPException(
                status_code=409,
                detail="Initial assessment already completed"
            )

        return build_start_response(existing_attempt)

    questions = (
        db.query(InitialQuizQuestion)
        .join(
            Subtopic,
            InitialQuizQuestion.subtopic_id == Subtopic.id
        )
        .filter(
            Subtopic.course_id == course_id
        )
        .order_by(
            Subtopic.sequence_order,
            InitialQuizQuestion.id
        )
        .all()
    )

    if not questions:
        raise HTTPException(
            status_code=400,
            detail="Course has no initial quiz questions"
        )

    attempt = InitialQuizAttempt(
        learner_id=current_user.id,
        course_id=course_id,
        status="in_progress"
    )

    db.add(attempt)
    db.flush()

    for question in questions:

        snapshot = {
            "question": question.question,
            "option_a": question.option_a,
            "option_b": question.option_b,
            "option_c": question.option_c,
            "option_d": question.option_d,
            "correct_option": question.correct_option,
            "explanation": question.explanation,
            "difficulty": question.difficulty,
            "subtopic_title": question.subtopic.title
        }

        db.add(
            InitialQuizAnswer(
                attempt_id=attempt.id,
                question_id=question.id,
                subtopic_id=question.subtopic_id,
                question_snapshot=snapshot
            )
        )

    try:
        db.commit()
    except IntegrityError:
        db.rollback()

        # Another concurrent request may have created the attempt.
        raise HTTPException(
            status_code=409,
            detail="Assessment already started. Retry to resume."
        )

    attempt = get_attempt(
        db,
        current_user.id,
        course_id
    )

    return build_start_response(attempt)

@router.post(
    "/courses/{course_id}/assessment/submit",
    response_model=AssessmentReport
)
def submit_assessment(
    course_id: int,
    payload: AssessmentSubmitRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    require_learner(current_user)

    attempt = get_attempt(
        db,
        current_user.id,
        course_id
    )

    if attempt is None:
        raise HTTPException(
            status_code=404,
            detail="Assessment not started"
        )

    if attempt.status == "submitted":
        raise HTTPException(
            status_code=409,
            detail="Assessment already submitted"
        )

    answer_map = {}

    for item in payload.answers:

        if item.question_id in answer_map:
            raise HTTPException(
                status_code=422,
                detail="Duplicate question ID in submission"
            )

        answer_map[item.question_id] = item.selected_option

    valid_question_ids = {
        answer.question_id
        for answer in attempt.answers
    }

    if not set(answer_map).issubset(valid_question_ids):
        raise HTTPException(
            status_code=422,
            detail="Submission contains invalid question IDs"
        )

    for answer in attempt.answers:

        selected = answer_map.get(answer.question_id)

        answer.selected_option = selected

        if selected is None:
            answer.is_correct = None
        else:
            answer.is_correct = (
                selected
                == answer.question_snapshot["correct_option"]
            )

    attempt.status = "submitted"
    attempt.submitted_at = datetime.now(timezone.utc)

    db.commit()

    course = db.query(Course).filter(
        Course.id == course_id
    ).first()

    attempt = get_attempt(
        db,
        current_user.id,
        course_id
    )

    return generate_assessment_report(
        attempt,
        course
    )

@router.get(
    "/courses/{course_id}/assessment/report",
    response_model=AssessmentReport
)
def get_my_assessment_report(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    require_learner(current_user)

    attempt = get_attempt(
        db,
        current_user.id,
        course_id
    )

    if attempt is None or attempt.status != "submitted":
        raise HTTPException(
            status_code=404,
            detail="Completed assessment report not found"
        )

    course = db.query(Course).filter(
        Course.id == course_id
    ).first()

    return generate_assessment_report(
        attempt,
        course
    )

@router.get(
    "/admin/courses/{course_id}/learners/{learner_id}/report",
    response_model=AssessmentReport
)
def get_learner_report(
    course_id: int,
    learner_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    course = db.query(Course).filter(
        Course.id == course_id
    ).first()

    if course is None:
        raise HTTPException(
            status_code=404,
            detail="Course not found"
        )

    attempt = get_attempt(
        db,
        learner_id,
        course_id
    )

    if attempt is None or attempt.status != "submitted":
        raise HTTPException(
            status_code=404,
            detail="Completed learner report not found"
        )

    return generate_assessment_report(
        attempt,
        course
    )

