"""会话管理路由：列表、新建、详情、重命名/切换模型、删除、消息列表。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..model_catalog import default_model_id, get_model_spec
from ..models import Conversation, Message, User, utcnow
from ..schemas import (
    DEFAULT_TITLE,
    ConversationCreate,
    ConversationOut,
    ConversationUpdate,
    MessageOut,
)

router = APIRouter(prefix="/conversations", tags=["conversations"])


def get_owned_conversation(db: Session, user: User, conversation_id: int) -> Conversation:
    """按 ID + 归属查询会话；不存在或不属于当前用户统一返回 404。"""
    conversation = db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user.id,
        )
    )
    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")
    return conversation


def validate_model_or_422(model_id: str) -> str:
    spec = get_model_spec(model_id)
    if spec is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="不支持的模型")
    return spec.id


@router.get("", response_model=list[ConversationOut])
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Conversation]:
    return list(
        db.scalars(
            select(Conversation)
            .where(Conversation.user_id == current_user.id)
            .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        ).all()
    )


@router.post("", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: ConversationCreate | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Conversation:
    payload = payload or ConversationCreate()
    model_id = validate_model_or_422(payload.model) if payload.model else default_model_id()
    conversation = Conversation(
        user_id=current_user.id,
        title=payload.title or DEFAULT_TITLE,
        model=model_id,
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


@router.get("/{conversation_id}", response_model=ConversationOut)
def get_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Conversation:
    return get_owned_conversation(db, current_user, conversation_id)


@router.patch("/{conversation_id}", response_model=ConversationOut)
def update_conversation(
    conversation_id: int,
    payload: ConversationUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Conversation:
    conversation = get_owned_conversation(db, current_user, conversation_id)
    if payload.model is not None:
        conversation.model = validate_model_or_422(payload.model)
    if payload.title is not None:
        conversation.title = payload.title
    conversation.updated_at = utcnow()
    db.commit()
    db.refresh(conversation)
    return conversation


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    conversation = get_owned_conversation(db, current_user, conversation_id)
    db.delete(conversation)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{conversation_id}/messages", response_model=list[MessageOut])
def list_messages(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Message]:
    get_owned_conversation(db, current_user, conversation_id)
    messages = db.scalars(
        select(Message).where(Message.conversation_id == conversation_id).order_by(Message.id.asc())
    ).all()
    # 过滤异常中断留下的空占位助手消息
    return [
        message
        for message in messages
        if not (
            message.role == "assistant"
            and not message.content
            and not message.reasoning_content
            and message.status == "completed"
        )
    ]
