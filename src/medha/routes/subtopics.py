from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from medha.database import get_db

from medha.middlewares.dependencies import (
    get_current_user,
    require_admin
)

from medha.models import User
from medha.models.course import Course
from medha.models.subtopic import Subtopic

from medha.schemas.subtopic import (
    SubtopicCreate,
    SubtopicUpdate,
    SubtopicResponse
)
from medha.services.course_lock import ensure_course_editable


router = APIRouter()

@router.post(
    "/courses/{course_id}/subtopics",
    response_model=SubtopicResponse,
    status_code=status.HTTP_201_CREATED
)
def create_subtopic(
    course_id: int,
    payload: SubtopicCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    course = db.query(Course).filter(
        Course.id == course_id
    ).first()

    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found"
        )

    ensure_course_editable(course)

    subtopic = Subtopic(
        course_id=course_id,
        title=payload.title,
        description=payload.description,
        sequence_order=payload.sequence_order
    )

    db.add(subtopic)
    db.commit()
    db.refresh(subtopic)

    return subtopic

@router.get(
    "/courses/{course_id}/subtopics",
    response_model=list[SubtopicResponse]
)
def get_course_subtopics(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    course = db.query(Course).filter(
        Course.id == course_id
    ).first()

    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found"
        )

    if (
        current_user.role != "admin"
        and not course.is_published
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found"
        )

    subtopics = db.query(Subtopic).filter(
        Subtopic.course_id == course_id
    ).order_by(
        Subtopic.sequence_order,
        Subtopic.id
    ).all()

    return subtopics

@router.get(
    "/subtopics/{subtopic_id}",
    response_model=SubtopicResponse
)
def get_subtopic(
    subtopic_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    subtopic = db.query(Subtopic).filter(
        Subtopic.id == subtopic_id
    ).first()

    if subtopic is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subtopic not found"
        )

    if (
        current_user.role != "admin"
        and not subtopic.course.is_published
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subtopic not found"
        )

    return subtopic


@router.patch(
    "/subtopics/{subtopic_id}",
    response_model=SubtopicResponse
)
def update_subtopic(
    subtopic_id: int,
    payload: SubtopicUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    subtopic = db.query(Subtopic).filter(
        Subtopic.id == subtopic_id
    ).first()

    if subtopic is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subtopic not found"
        )

    ensure_course_editable(subtopic.course)

    update_data = payload.model_dump(
        exclude_unset=True
    )

    if "title" in update_data:
        title = update_data["title"]

        if title is None or not title.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Subtopic title cannot be empty"
            )

        update_data["title"] = title.strip()

    if (
        "sequence_order" in update_data
        and update_data["sequence_order"] is None
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Sequence order cannot be null"
        )

    for key, value in update_data.items():
        setattr(subtopic, key, value)

    db.commit()
    db.refresh(subtopic)

    return subtopic