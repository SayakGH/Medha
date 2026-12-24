from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from medha.database import get_db
from medha.middlewares.dependencies import require_admin
from medha.models import User
from medha.schemas import UserResponse

router = APIRouter()


@router.get("/", response_model=list[UserResponse])
def get_all_users(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> list[User]:
    return db.query(User).all()
