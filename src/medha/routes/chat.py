from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from medha.database import get_db
from medha.middlewares.dependencies import get_current_user
from medha.models import User
from medha.models.chat import ChatConversation
from medha.models.course import Course
from medha.models.subtopic import Subtopic
from medha.schemas.chat import (
    ChatConversationSummary,
    ChatHistoryResponse,
    ChatRequest,
    ChatResponse,
)
from medha.workflow.rag_workflow import (
    get_conversation_history,
    run_course_rag_chat,
)

router = APIRouter()


def _get_accessible_course(
    course_id: int,
    db: Session,
    current_user: User,
) -> Course:
    course = db.query(Course).filter(Course.id == course_id).first()
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )
    if current_user.role != "admin" and not course.is_published:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )
    return course


@router.post("/courses/{course_id}/chat", response_model=ChatResponse)
def chat_with_course_documents(
    course_id: int,
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_accessible_course(course_id, db, current_user)

    if payload.subtopic_id is not None:
        subtopic = (
            db.query(Subtopic)
            .filter(
                Subtopic.id == payload.subtopic_id,
                Subtopic.course_id == course_id,
            )
            .first()
        )
        if subtopic is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Subtopic not found",
            )

    message_text = payload.message.strip()
    if not message_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message cannot be empty",
        )

    if payload.conversation_id is None:
        conversation = ChatConversation(
            id=uuid4().hex,
            course_id=course_id,
            user_id=current_user.id,
            title=message_text[:100],
        )
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
    else:
        conversation = (
            db.query(ChatConversation)
            .filter(
                ChatConversation.id == payload.conversation_id,
                ChatConversation.course_id == course_id,
                ChatConversation.user_id == current_user.id,
            )
            .first()
        )
        if conversation is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found",
            )

    answer, sources = run_course_rag_chat(
        user_id=current_user.id,
        course_id=course_id,
        conversation_id=conversation.id,
        message=message_text,
        subtopic_id=payload.subtopic_id,
    )

    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()

    return ChatResponse(
        conversation_id=conversation.id,
        course_id=course_id,
        answer=answer,
        sources=sources,
    )


@router.get(
    "/courses/{course_id}/conversations",
    response_model=list[ChatConversationSummary],
)
def list_course_conversations(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_accessible_course(course_id, db, current_user)
    return (
        db.query(ChatConversation)
        .filter(
            ChatConversation.course_id == course_id,
            ChatConversation.user_id == current_user.id,
        )
        .order_by(ChatConversation.updated_at.desc())
        .all()
    )


@router.get(
    "/courses/{course_id}/chat/{conversation_id}/history",
    response_model=ChatHistoryResponse,
)
def get_course_chat_history(
    course_id: int,
    conversation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_accessible_course(course_id, db, current_user)
    conversation = (
        db.query(ChatConversation)
        .filter(
            ChatConversation.id == conversation_id,
            ChatConversation.course_id == course_id,
            ChatConversation.user_id == current_user.id,
        )
        .first()
    )
    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    messages = get_conversation_history(
        user_id=current_user.id,
        course_id=course_id,
        conversation_id=conversation_id,
    )
    return ChatHistoryResponse(
        conversation_id=conversation_id,
        course_id=course_id,
        messages=messages,
    )
