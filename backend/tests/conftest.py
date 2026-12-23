"""pytest 公共夹具：使用 SQLite 内存库与 Mock 模式，不依赖外部服务。"""
from __future__ import annotations

import os

# 必须在导入 app 之前设置环境变量（Settings 在导入时读取）
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["JWT_SECRET"] = "test-secret-key"
os.environ["DEEPSEEK_MOCK"] = "true"
os.environ["DEEPSEEK_API_KEY"] = ""
os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "60"
os.environ["DB_CONNECT_RETRIES"] = "1"
os.environ["DB_CONNECT_INTERVAL_SECONDS"] = "0"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def reset_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


def register_user(client: TestClient, username: str = "alice", password: str = "secret123") -> dict:
    response = client.post("/api/auth/register", json={"username": username, "password": password})
    assert response.status_code == 201, response.text
    return response.json()


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def alice(client: TestClient):
    data = register_user(client, "alice")
    return {"token": data["access_token"], "user": data["user"], "headers": auth_headers(data["access_token"])}


@pytest.fixture
def bob(client: TestClient):
    data = register_user(client, "bob")
    return {"token": data["access_token"], "user": data["user"], "headers": auth_headers(data["access_token"])}
