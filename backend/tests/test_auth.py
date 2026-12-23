"""认证模块测试。"""
from __future__ import annotations

from sqlalchemy import select

from app.database import SessionLocal
from app.models import User
from app.security import decode_access_token

from .conftest import auth_headers, register_user


def test_register_returns_token_and_hashes_password(client):
    response = client.post("/api/auth/register", json={"username": "  alice  ", "password": "secret123"})
    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["username"] == "alice"
    assert body["user"]["created_at"].endswith("Z")
    assert decode_access_token(body["access_token"]) == body["user"]["id"]

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == "alice"))
        assert user is not None
        assert user.password_hash != "secret123"
        assert user.password_hash.startswith("$2b$")


def test_register_duplicate_username_returns_409(client):
    register_user(client, "alice")
    response = client.post("/api/auth/register", json={"username": "alice", "password": "another123"})
    assert response.status_code == 409
    assert response.json()["detail"] == "用户名已被注册"


def test_register_supports_chinese_username(client):
    response = client.post("/api/auth/register", json={"username": "小明_01", "password": "secret123"})
    assert response.status_code == 201
    assert response.json()["user"]["username"] == "小明_01"


def test_register_validation_errors(client):
    cases = [
        {"username": "a", "password": "secret123"},
        {"username": "bad name", "password": "secret123"},
        {"username": "alice", "password": "12345"},
        {"username": "alice", "password": "密" * 30},  # 90 字节，超过 bcrypt 72 字节上限
    ]
    for payload in cases:
        response = client.post("/api/auth/register", json=payload)
        assert response.status_code == 422, payload


def test_login_success(client):
    register_user(client, "alice", "secret123")
    response = client.post("/api/auth/login", json={"username": "alice", "password": "secret123"})
    assert response.status_code == 200
    body = response.json()
    assert body["user"]["username"] == "alice"
    assert body["access_token"]


def test_login_failures_share_same_message(client):
    register_user(client, "alice", "secret123")
    wrong_password = client.post("/api/auth/login", json={"username": "alice", "password": "wrong-pass"})
    unknown_user = client.post("/api/auth/login", json={"username": "nobody", "password": "secret123"})
    assert wrong_password.status_code == 401
    assert unknown_user.status_code == 401
    assert wrong_password.json()["detail"] == unknown_user.json()["detail"] == "用户名或密码错误"


def test_me_requires_valid_token(client, alice):
    ok = client.get("/api/auth/me", headers=alice["headers"])
    assert ok.status_code == 200
    assert ok.json()["username"] == "alice"

    missing = client.get("/api/auth/me")
    assert missing.status_code == 401

    forged = client.get("/api/auth/me", headers=auth_headers("not-a-real-token"))
    assert forged.status_code == 401

    expired = client.get("/api/auth/me", headers=auth_headers("eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.bad"))
    assert expired.status_code == 401
