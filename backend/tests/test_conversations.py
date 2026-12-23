"""会话管理与元数据接口测试。"""
from __future__ import annotations

from sqlalchemy import func, select

from app.database import SessionLocal
from app.models import Message


def _create(client, headers, **payload):
    response = client.post("/api/conversations", json=payload or None, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_health_and_models(client, alice):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "database": "ok", "mock": True, "version": "1.0.0"}

    models = client.get("/api/models", headers=alice["headers"])
    assert models.status_code == 200
    body = models.json()
    assert [item["id"] for item in body] == ["deepseek-flash", "deepseek-v4-pro"]
    assert body[0]["capabilities"] == {
        "thinking": True,
        "web_search": True,
        "web_search_mode": "native",
    }
    assert body[1]["capabilities"]["web_search_mode"] == "rag_fallback"

    assert client.get("/api/models").status_code == 401


def test_create_conversation_defaults(client, alice):
    conversation = _create(client, alice["headers"])
    assert conversation["title"] == "新对话"
    assert conversation["model"] == "deepseek-flash"
    assert conversation["created_at"].endswith("Z")


def test_create_conversation_with_title_and_model(client, alice):
    conversation = _create(client, alice["headers"], title="  我的会话  ", model="deepseek-v4-pro")
    assert conversation["title"] == "我的会话"
    assert conversation["model"] == "deepseek-v4-pro"


def test_create_conversation_rejects_invalid_model_and_title(client, alice):
    bad_model = client.post("/api/conversations", json={"model": "gpt-4"}, headers=alice["headers"])
    assert bad_model.status_code == 422

    bad_title = client.post("/api/conversations", json={"title": "   "}, headers=alice["headers"])
    assert bad_title.status_code == 422

    too_long = client.post("/api/conversations", json={"title": "x" * 61}, headers=alice["headers"])
    assert too_long.status_code == 422


def test_list_conversations_ordered_and_isolated(client, alice, bob):
    first = _create(client, alice["headers"], title="第一个")
    second = _create(client, alice["headers"], title="第二个")
    _create(client, bob["headers"], title="Bob 的会话")

    # 重命名第一个会话后，它应排到最前
    renamed = client.patch(f"/api/conversations/{first['id']}", json={"title": "第一个（已更新）"}, headers=alice["headers"])
    assert renamed.status_code == 200

    listed = client.get("/api/conversations", headers=alice["headers"])
    assert listed.status_code == 200
    items = listed.json()
    assert [item["id"] for item in items] == [first["id"], second["id"]]
    assert all(item["title"] != "Bob 的会话" for item in items)


def test_get_conversation_and_404(client, alice):
    conversation = _create(client, alice["headers"])
    ok = client.get(f"/api/conversations/{conversation['id']}", headers=alice["headers"])
    assert ok.status_code == 200
    assert ok.json()["id"] == conversation["id"]
    assert client.get("/api/conversations/99999", headers=alice["headers"]).status_code == 404


def test_rename_validation(client, alice):
    conversation = _create(client, alice["headers"])
    url = f"/api/conversations/{conversation['id']}"

    blank = client.patch(url, json={"title": "   "}, headers=alice["headers"])
    assert blank.status_code == 422

    too_long = client.patch(url, json={"title": "标" * 61}, headers=alice["headers"])
    assert too_long.status_code == 422

    empty_body = client.patch(url, json={}, headers=alice["headers"])
    assert empty_body.status_code == 422

    ok = client.patch(url, json={"title": "  新标题  "}, headers=alice["headers"])
    assert ok.status_code == 200
    assert ok.json()["title"] == "新标题"


def test_update_model(client, alice):
    conversation = _create(client, alice["headers"])
    url = f"/api/conversations/{conversation['id']}"
    ok = client.patch(url, json={"model": "deepseek-v4-pro"}, headers=alice["headers"])
    assert ok.status_code == 200
    assert ok.json()["model"] == "deepseek-v4-pro"

    bad = client.patch(url, json={"model": "unknown-model"}, headers=alice["headers"])
    assert bad.status_code == 422


def test_ownership_isolation(client, alice, bob):
    conversation = _create(client, alice["headers"], title="Alice 私有")
    url = f"/api/conversations/{conversation['id']}"

    assert client.get(url, headers=bob["headers"]).status_code == 404
    assert client.patch(url, json={"title": "篡改"}, headers=bob["headers"]).status_code == 404
    assert client.delete(url, headers=bob["headers"]).status_code == 404
    assert client.get(f"{url}/messages", headers=bob["headers"]).status_code == 404

    # 原会话不受影响
    still_there = client.get(url, headers=alice["headers"])
    assert still_there.status_code == 200
    assert still_there.json()["title"] == "Alice 私有"


def test_delete_conversation_cascades_messages(client, alice):
    conversation = _create(client, alice["headers"])
    conversation_id = conversation["id"]

    with SessionLocal() as db:
        db.add_all(
            [
                Message(conversation_id=conversation_id, role="user", content="你好"),
                Message(conversation_id=conversation_id, role="assistant", content="你好！", status="completed"),
            ]
        )
        db.commit()
        assert db.scalar(select(func.count()).select_from(Message)) == 2

    deleted = client.delete(f"/api/conversations/{conversation_id}", headers=alice["headers"])
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert client.get(f"/api/conversations/{conversation_id}", headers=alice["headers"]).status_code == 404
    assert client.get(f"/api/conversations/{conversation_id}/messages", headers=alice["headers"]).status_code == 404

    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Message)) == 0


def test_messages_hides_empty_completed_placeholder(client, alice):
    conversation = _create(client, alice["headers"])
    conversation_id = conversation["id"]
    with SessionLocal() as db:
        db.add_all(
            [
                Message(conversation_id=conversation_id, role="user", content="问题"),
                Message(conversation_id=conversation_id, role="assistant", content="", status="completed"),
                Message(conversation_id=conversation_id, role="assistant", content="回答", status="completed"),
                Message(conversation_id=conversation_id, role="assistant", content="", reasoning_content="思考", status="completed"),
            ]
        )
        db.commit()

    response = client.get(f"/api/conversations/{conversation_id}/messages", headers=alice["headers"])
    assert response.status_code == 200
    contents = [item["content"] for item in response.json()]
    assert contents == ["问题", "回答", ""]
