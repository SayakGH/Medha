from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from medha.database import get_db
from medha.middlewares.dependencies import (
    get_current_user,
    require_admin
)
from medha.models import User
from medha.models.course import Course
from medha.schemas.course import (
    CourseCreate,
    CourseUpdate,
    CourseResponse
)

from medha.schemas.publishing import CoursePublishingStatus

from medha.services.publishing import (
    validate_course_for_publishing
)

from medha.services.course_lock import ensure_course_editable


router = APIRouter()

@router.post(
    "/",
    response_model=CourseResponse,
    status_code=status.HTTP_201_CREATED
)
def create_course(
    payload: CourseCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    course = Course(
        title=payload.title,
        description=payload.description,
        created_by=admin.id,
        is_published=False
    )

    db.add(course)
    db.commit()
    db.refresh(course)

    return course

@router.get(
    "/",
    response_model=list[CourseResponse]
)
def get_courses(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    query = db.query(Course)

    if current_user.role != "admin":
        query = query.filter(
            Course.is_published.is_(True)
        )

    return query.order_by(Course.id).all()

@router.get(
    "/{course_id}",
    response_model=CourseResponse
)
def get_course(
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

    return course

@router.patch(
    "/{course_id}",
    response_model=CourseResponse
)
def update_course(
    course_id: int,
    payload: CourseUpdate,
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

    update_data = payload.model_dump(
        exclude_unset=True
    )

    if "title" in update_data:
        title = update_data["title"]
        if title is None or not title.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Course title cannot be empty"
            )
        update_data["title"] = title.strip()

    for key, value in update_data.items():
        setattr(course, key, value)

    db.commit()
    db.refresh(course)

    return course

@router.get(
    "/{course_id}/publish-status",
    response_model=CoursePublishingStatus
)
def get_publish_status(
    course_id: int,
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

    return validate_course_for_publishing(
        db=db,
        course=course
    )


@router.patch(
    "/{course_id}/publish",
    response_model=CoursePublishingStatus
)
def publish_course(
    course_id: int,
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

    validation = validate_course_for_publishing(
        db=db,
        course=course
    )

    if not validation.can_publish:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "Course is not ready for publishing",
                "validation": validation.model_dump()
            }
        )

    if not course.is_published:
        course.is_published = True

        db.commit()
        db.refresh(course)

    return validate_course_for_publishing(
        db=db,
        course=course
    )