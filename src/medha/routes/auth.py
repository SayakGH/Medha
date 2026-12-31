from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from medha.config import settings
from medha.database import get_db
from medha.repositories import AuthRepository, UserRepository
from medha.middlewares.dependencies import get_current_user
from medha.models import User
from medha.schemas import (
    RefreshTokenRequest,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
)
from medha.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)

router = APIRouter()


@router.post("/signup", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: UserCreate, db: Session = Depends(get_db)) -> User:
    existing_user = AuthRepository(db).user_by_username_or_email(payload.username, payload.email)
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username or email already registered",
        )

    user = User(
        username=payload.username,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role="learner",
        is_active=True,
    )
    try:
        AuthRepository(db).save(user)
    except IntegrityError:
        AuthRepository(db).rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username or email already registered",
        )

    return user


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)) -> TokenResponse:
    user = AuthRepository(db).user_by_email(payload.email)
    if user is None or not verify_password(payload.password, user.hashed_password) or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    access_token = create_access_token(user.id)
    raw_refresh_token = create_refresh_token()
    expires_at = datetime.now(timezone.utc) + timedelta(
        days=settings.REFRESH_TOKEN_EXPIRE_DAYS
    )

    AuthRepository(db).add_refresh_token(user.id, hash_refresh_token(raw_refresh_token), expires_at)

    return TokenResponse(access_token=access_token, refresh_token=raw_refresh_token)


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshTokenRequest, db: Session = Depends(get_db)) -> TokenResponse:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired refresh token",
    )

    token_hash = hash_refresh_token(payload.refresh_token)
    stored_token = AuthRepository(db).refresh_token_for_update(token_hash)

    if stored_token is None or stored_token.is_revoked:
        raise unauthorized

    now = datetime.now(timezone.utc)
    expires_at = stored_token.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise unauthorized

    user = UserRepository(db).user_by_id(stored_token.user_id)
    if user is None or not user.is_active:
        raise unauthorized

    updated = AuthRepository(db).revoke_refresh_token_by_id(stored_token.id)
    if updated != 1:
        AuthRepository(db).rollback()
        raise unauthorized

    new_access_token = create_access_token(user.id)
    new_raw_refresh_token = create_refresh_token()
    new_expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    AuthRepository(db).add_refresh_token(user.id, hash_refresh_token(new_raw_refresh_token), new_expires_at)

    return TokenResponse(access_token=new_access_token, refresh_token=new_raw_refresh_token)

@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    payload: RefreshTokenRequest,
    db: Session = Depends(get_db),
):
    token_hash = hash_refresh_token(payload.refresh_token)

    AuthRepository(db).revoke_refresh_token_by_hash(token_hash)

@router.get("/me",response_model=UserResponse)
def get_user(
    user:User=Depends(get_current_user)
):
    return user
