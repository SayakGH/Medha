from fastapi import HTTPException


def ensure_course_editable(course):

    if course.is_published:
        raise HTTPException(
            status_code=409,
            detail=(
                "Published courses cannot be modified. "
                "Create a new course version instead."
            )
        )