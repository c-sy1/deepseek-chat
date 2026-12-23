"""流式对话路由：SSE 事件推送与消息落库。"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import SessionLocal, get_db
from ..deps import get_current_user
from ..model_catalog import get_model_spec
from ..models import Conversation, Message, User, utcnow
from ..schemas import DEFAULT_TITLE, ChatRequest
from ..services.deepseek import DeepSeekError, stream_chat
from ..services.sse import PING_FRAME, iter_with_heartbeat, sse_frame

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])

STREAM_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


def build_title(content: str) -> str:
    """用首条提问生成会话标题。"""
    cleaned = " ".join(content.split())
    return cleaned if len(cleaned) <= 20 else f"{cleaned[:20]}…"


def _save_assistant_message(
    assistant_id: int,
    *,
    content: str,
    reasoning: str,
    sources: list[dict[str, Any]],
    citations: list[dict[str, Any]],
    usage: dict[str, Any] | None,
    status_value: str,
) -> None:
    """使用独立会话写回助手消息，避免请求级依赖提前关闭。"""
    with SessionLocal() as session:
        message = session.get(Message, assistant_id)
        if message is None:
            return
        message.content = content
        message.reasoning_content = reasoning or None
        message.status = status_value
        message.usage = usage
        message.annotations = (
            {"sources": sources, "citations": citations} if (sources or citations) else None
        )
        message.updated_at = utcnow()
        conversation = session.get(Conversation, message.conversation_id)
        if conversation is not None:
            conversation.updated_at = utcnow()
        session.commit()


async def _generate(
    *,
    conversation_id: int,
    assistant_id: int,
    user_message_id: int,
    history: list[dict[str, str]],
    question: str,
    model_id: str,
    thinking: bool,
    web_search: bool,
    title: str,
) -> AsyncIterator[str]:
    content_parts: list[str] = []
    reasoning_parts: list[str] = []
    sources: list[dict[str, Any]] = []
    citations: list[dict[str, Any]] = []
    usage: dict[str, Any] | None = None
    finish_reason: str | None = None

    def snapshot(status_value: str) -> None:
        _save_assistant_message(
            assistant_id,
            content="".join(content_parts),
            reasoning="".join(reasoning_parts),
            sources=sources,
            citations=citations,
            usage=usage,
            status_value=status_value,
        )

    yield sse_frame(
        "start",
        {
            "conversation_id": conversation_id,
            "user_message_id": user_message_id,
            "assistant_message_id": assistant_id,
            "title": title,
            "model": model_id,
        },
    )

    try:
        async for event in iter_with_heartbeat(
            stream_chat(
                history,
                question=question,
                model_id=model_id,
                thinking=thinking,
                web_search=web_search,
            )
        ):
            if event is None:
                yield PING_FRAME
                continue

            kind = event["kind"]
            if kind == "thinking":
                delta = event.get("delta") or ""
                if not delta:
                    continue
                reasoning_parts.append(delta)
                yield sse_frame("thinking", {"delta": delta})
            elif kind == "content":
                delta = event.get("delta") or ""
                if not delta:
                    continue
                content_parts.append(delta)
                yield sse_frame("content", {"delta": delta})
            elif kind == "search":
                data = {key: value for key, value in event.items() if key != "kind"}
                if data.get("type") == "search_completed":
                    for source in data.get("sources") or []:
                        if isinstance(source, dict) and source.get("url"):
                            sources.append(source)
                elif data.get("type") == "call_completed":
                    call = data.get("call") or {}
                    for source in call.get("sources") or []:
                        if isinstance(source, dict) and source.get("url"):
                            sources.append(source)
                yield sse_frame("search", data)
            elif kind == "meta":
                usage = event.get("usage") or usage
                finish_reason = event.get("finish_reason") or finish_reason
                citations = event.get("citations") or citations
                for source in event.get("sources") or []:
                    if isinstance(source, dict) and source.get("url"):
                        sources.append(source)
    except asyncio.CancelledError:
        # 客户端断开或点击停止：保存已生成内容后继续向上传递取消信号
        snapshot("stopped")
        raise
    except DeepSeekError as exc:
        logger.warning("对话失败：%s", exc.code)
        snapshot("error")
        yield sse_frame("error", {"code": exc.code, "message": exc.message, "message_id": assistant_id})
        return
    except Exception:  # noqa: BLE001 - 兜底错误需要转成前端可读事件
        logger.exception("对话过程出现未预期异常")
        snapshot("error")
        yield sse_frame(
            "error",
            {"code": "internal_error", "message": "服务内部错误，请稍后重试", "message_id": assistant_id},
        )
        return

    snapshot("completed")
    yield sse_frame(
        "done",
        {
            "conversation_id": conversation_id,
            "message_id": assistant_id,
            "status": "completed",
            "finish_reason": finish_reason or "stop",
            "usage": usage,
            "title": title,
            "sources": sources,
        },
    )


@router.post("/stream")
def chat_stream(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    settings = get_settings()
    if len(payload.content) > settings.max_content_chars:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"消息内容过长（最多 {settings.max_content_chars} 字符）",
        )

    spec = get_model_spec(payload.model)
    if spec is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="不支持的模型")

    if payload.conversation_id is None:
        conversation = Conversation(user_id=current_user.id, title=DEFAULT_TITLE, model=spec.id)
        db.add(conversation)
        db.flush()
    else:
        conversation = db.scalar(
            select(Conversation).where(
                Conversation.id == payload.conversation_id,
                Conversation.user_id == current_user.id,
            )
        )
        if conversation is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")

    recent = db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation.id)
        .order_by(Message.id.desc())
        .limit(settings.max_history_messages)
    ).all()
    history = [
        {"role": message.role, "content": message.content}
        for message in reversed(recent)
        if message.content and message.role in {"user", "assistant"}
    ]

    title = conversation.title
    if title == DEFAULT_TITLE:
        title = build_title(payload.content)
        conversation.title = title

    user_message = Message(
        conversation_id=conversation.id,
        role="user",
        content=payload.content,
        model=spec.id,
        thinking_enabled=payload.thinking,
        web_search_enabled=payload.web_search,
        status="completed",
    )
    assistant_message = Message(
        conversation_id=conversation.id,
        role="assistant",
        content="",
        model=spec.id,
        thinking_enabled=payload.thinking,
        web_search_enabled=payload.web_search,
        status="streaming",
    )
    conversation.model = spec.id
    conversation.updated_at = utcnow()
    db.add_all([user_message, assistant_message])
    db.commit()
    db.refresh(user_message)
    db.refresh(assistant_message)

    return StreamingResponse(
        _generate(
            conversation_id=conversation.id,
            assistant_id=assistant_message.id,
            user_message_id=user_message.id,
            history=history,
            question=payload.content,
            model_id=spec.id,
            thinking=payload.thinking,
            web_search=payload.web_search,
            title=title,
        ),
        media_type="text/event-stream",
        headers=STREAM_HEADERS,
    )
