from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status
)

from sqlalchemy.orm import Session

from medha.database import get_db

from medha.middlewares.dependencies import (
    get_current_user,
    require_admin
)

from medha.models import User
from medha.models.course import Course
from medha.models.subtopic import Subtopic
from medha.models.initial_quiz import InitialQuizQuestion

from medha.schemas.initial_quiz import (
    QuestionCreate,
    QuestionBulkCreate,
    QuestionUpdate,
    QuestionAdminResponse,
    InitialQuizResponse
)
from medha.services.course_lock import ensure_course_editable


router = APIRouter()

@router.post(
    "/subtopics/{subtopic_id}/questions",
    response_model=QuestionAdminResponse,
    status_code=status.HTTP_201_CREATED
)
def create_question(
    subtopic_id: int,
    payload: QuestionCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    subtopic = db.query(Subtopic).filter(
        Subtopic.id == subtopic_id
    ).first()

    if subtopic is None:
        raise HTTPException(
            status_code=404,
            detail="Subtopic not found"
        )

    ensure_course_editable(subtopic.course)

    question = InitialQuizQuestion(
        subtopic_id=subtopic_id,
        **payload.model_dump()
    )

    db.add(question)
    db.commit()
    db.refresh(question)

    return question

@router.post(
    "/subtopics/{subtopic_id}/questions/bulk",
    response_model=list[QuestionAdminResponse],
    status_code=status.HTTP_201_CREATED
)
def create_questions_bulk(
    subtopic_id: int,
    payload: QuestionBulkCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    subtopic = db.query(Subtopic).filter(
        Subtopic.id == subtopic_id
    ).first()

    if subtopic is None:
        raise HTTPException(
            status_code=404,
            detail="Subtopic not found"
        )

    ensure_course_editable(subtopic.course)

    questions = [
        InitialQuizQuestion(
            subtopic_id=subtopic_id,
            **item.model_dump()
        )
        for item in payload.questions
    ]

    db.add_all(questions)

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    for question in questions:
        db.refresh(question)

    return questions


@router.get(
    "/subtopics/{subtopic_id}/questions",
    response_model=list[QuestionAdminResponse]
)
def get_subtopic_questions(
    subtopic_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    subtopic = db.query(Subtopic).filter(
        Subtopic.id == subtopic_id
    ).first()

    if subtopic is None:
        raise HTTPException(
            status_code=404,
            detail="Subtopic not found"
        )

    return db.query(InitialQuizQuestion).filter(
        InitialQuizQuestion.subtopic_id == subtopic_id
    ).order_by(
        InitialQuizQuestion.id
    ).all()

@router.patch(
    "/questions/{question_id}",
    response_model=QuestionAdminResponse
)
def update_question(
    question_id: int,
    payload: QuestionUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    question = db.query(InitialQuizQuestion).filter(
        InitialQuizQuestion.id == question_id
    ).first()

    if question is None:
        raise HTTPException(
            status_code=404,
            detail="Question not found"
        )

    ensure_course_editable(question.subtopic.course)

    update_data = payload.model_dump(
        exclude_unset=True
    )

    required_fields = {
        "question",
        "option_a",
        "option_b",
        "option_c",
        "option_d",
        "correct_option",
        "difficulty"
    }

    for field in required_fields:
        if field in update_data and update_data[field] is None:
            raise HTTPException(
                status_code=422,
                detail=f"{field} cannot be null"
            )

    for key, value in update_data.items():
        setattr(question, key, value)

    db.commit()
    db.refresh(question)

    return question


@router.delete(
    "/questions/{question_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_question(
    question_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    question = db.query(InitialQuizQuestion).filter(
        InitialQuizQuestion.id == question_id
    ).first()

    if question is None:
        raise HTTPException(
            status_code=404,
            detail="Question not found"
        )

    ensure_course_editable(question.subtopic.course)

    db.delete(question)
    db.commit()

@router.get(
    "/courses/{course_id}/initial-quiz",
    response_model=InitialQuizResponse
)
def get_initial_quiz(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    if current_user.role != "learner":
        raise HTTPException(
            status_code=403,
            detail="Learner access required"
        )

    course = db.query(Course).filter(
        Course.id == course_id,
        Course.is_published.is_(True)
    ).first()

    if course is None:
        raise HTTPException(
            status_code=404,
            detail="Published course not found"
        )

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

    return InitialQuizResponse(
        course_id=course_id,
        total_questions=len(questions),
        questions=questions
    )