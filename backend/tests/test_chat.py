"""SSE 流式对话接口测试（Mock 模式）。"""
from __future__ import annotations

import json

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Conversation, Message

CHAT_URL = "/api/chat/stream"


def parse_sse(text: str) -> list[tuple[str, dict]]:
    """解析 SSE 文本为 (event, data) 列表，忽略心跳注释。"""
    events: list[tuple[str, dict]] = []
    for block in text.replace("\r\n", "\n").split("\n\n"):
        if not block.strip() or block.strip().startswith(":"):
            continue
        event_name = None
        data_lines: list[str] = []
        for line in block.split("\n"):
            if line.startswith("event:"):
                event_name = line[len("event:") :].strip()
            elif line.startswith("data:"):
                data_lines.append(line[len("data:") :].strip())
        if event_name:
            events.append((event_name, json.loads("".join(data_lines))))
    return events


def stream_chat(client, headers, **payload) -> list[tuple[str, dict]]:
    response = client.post(CHAT_URL, json=payload, headers=headers)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    return parse_sse(response.text)


def test_stream_requires_auth(client):
    assert client.post(CHAT_URL, json={"content": "你好"}).status_code == 401


def test_stream_creates_conversation_and_persists(client, alice):
    events = stream_chat(
        client,
        alice["headers"],
        content="用表格对比 SSE 与 WebSocket",
        model="deepseek-flash",
        thinking=True,
        web_search=False,
    )
    names = [name for name, _ in events]
    assert names[0] == "start"
    assert "thinking" in names
    assert "content" in names
    assert names[-1] == "done"

    start = events[0][1]
    assert start["model"] == "deepseek-flash"
    assert start["conversation_id"] > 0
    assert start["title"].startswith("用表格对比")

    thinking_text = "".join(data["delta"] for name, data in events if name == "thinking")
    content_text = "".join(data["delta"] for name, data in events if name == "content")
    assert thinking_text
    assert "##" in content_text
    assert "```" in content_text

    done = events[-1][1]
    assert done["status"] == "completed"
    assert done["usage"]["total_tokens"] > 0

    with SessionLocal() as session:
        messages = session.scalars(select(Message).order_by(Message.id)).all()
        assert [message.role for message in messages] == ["user", "assistant"]
        assert messages[1].status == "completed"
        assert messages[1].content == content_text
        assert messages[1].reasoning_content == thinking_text

        conversation = session.scalars(select(Conversation)).one()
        assert conversation.title == start["title"]


def test_stream_continues_existing_conversation(client, alice):
    created = client.post("/api/conversations", json={"title": "已有会话"}, headers=alice["headers"])
    assert created.status_code == 201
    conversation_id = created.json()["id"]

    events = stream_chat(
        client,
        alice["headers"],
        conversation_id=conversation_id,
        content="继续聊",
        model="deepseek-flash",
        thinking=False,
        web_search=False,
    )
    assert events[0][1]["conversation_id"] == conversation_id
    assert events[0][1]["title"] == "已有会话"
    assert "thinking" not in [name for name, _ in events]

    messages = client.get(
        f"/api/conversations/{conversation_id}/messages", headers=alice["headers"]
    ).json()
    assert [message["role"] for message in messages] == ["user", "assistant"]


def test_stream_web_search_native(client, alice):
    events = stream_chat(
        client,
        alice["headers"],
        content="今天有什么科技新闻",
        model="deepseek-flash",
        thinking=True,
        web_search=True,
    )
    search_types = [data["type"] for name, data in events if name == "search"]
    assert "search_started" in search_types
    assert "search_completed" in search_types

    done = events[-1][1]
    assert done["sources"]


def test_stream_web_search_rag_fallback(client, alice):
    events = stream_chat(
        client,
        alice["headers"],
        content="查一下最新的 SSE 规范",
        model="deepseek-v4-pro",
        thinking=False,
        web_search=True,
    )
    search_events = [data for name, data in events if name == "search"]
    assert any(item["type"] == "search_completed" and item["sources"] for item in search_events)

    with SessionLocal() as session:
        assistant = session.scalars(
            select(Message).where(Message.role == "assistant")
        ).one()
        assert assistant.annotations["sources"]


def test_stream_rejects_unknown_conversation(client, alice, bob):
    created = client.post("/api/conversations", json={}, headers=alice["headers"]).json()
    response = client.post(
        CHAT_URL,
        json={"conversation_id": created["id"], "content": "越权尝试"},
        headers=bob["headers"],
    )
    assert response.status_code == 404


def test_stream_validates_input(client, alice):
    assert client.post(CHAT_URL, json={"content": "   "}, headers=alice["headers"]).status_code == 422
    assert (
        client.post(
            CHAT_URL,
            json={"content": "你好", "model": "not-a-model"},
            headers=alice["headers"],
        ).status_code
        == 422
    )
