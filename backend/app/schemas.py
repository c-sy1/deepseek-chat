"""Pydantic 请求/响应模型。"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator, model_validator

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_\u4e00-\u9fff]{2,20}$")
DEFAULT_TITLE = "新对话"
DEFAULT_MODEL = "deepseek-flash"


def _iso_utc(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


# ---------------------------------------------------------------------------
# 认证
# ---------------------------------------------------------------------------
class RegisterRequest(BaseModel):
    username: str
    password: str

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        value = value.strip()
        if not USERNAME_PATTERN.fullmatch(value):
            raise ValueError("用户名需为 2–20 位中英文、数字或下划线")
        return value

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if len(value) < 6:
            raise ValueError("密码长度至少为 6 位")
        if len(value.encode("utf-8")) > 72:
            raise ValueError("密码过长（最多 72 字节）")
        return value


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("username")
    @classmethod
    def strip_username(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("请输入用户名")
        return value


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    created_at: datetime

    @field_serializer("created_at")
    def serialize_created_at(self, value: datetime) -> str:
        return _iso_utc(value) or ""


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------------------------------------------------------------------------
# 会话与消息
# ---------------------------------------------------------------------------
class ConversationCreate(BaseModel):
    title: str | None = None
    model: str | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not 1 <= len(value) <= 60:
            raise ValueError("会话标题长度需为 1–60 个字符")
        return value

    @field_validator("model")
    @classmethod
    def normalize_model(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("模型 ID 不能为空")
        return value


class ConversationUpdate(BaseModel):
    title: str | None = None
    model: str | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not 1 <= len(value) <= 60:
            raise ValueError("会话标题长度需为 1–60 个字符")
        return value

    @field_validator("model")
    @classmethod
    def normalize_model(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("模型 ID 不能为空")
        return value

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> "ConversationUpdate":
        if self.title is None and self.model is None:
            raise ValueError("至少需要提供 title 或 model 之一")
        return self


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    model: str
    created_at: datetime
    updated_at: datetime

    @field_serializer("created_at", "updated_at")
    def serialize_datetime(self, value: datetime) -> str:
        return _iso_utc(value) or ""


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    role: str
    content: str
    reasoning_content: str | None = None
    model: str | None = None
    thinking_enabled: bool = False
    web_search_enabled: bool = False
    status: str = "completed"
    annotations: dict[str, Any] | None = None
    usage: dict[str, Any] | None = None
    created_at: datetime

    @field_serializer("created_at")
    def serialize_created_at(self, value: datetime) -> str:
        return _iso_utc(value) or ""


# ---------------------------------------------------------------------------
# 对话与模型
# ---------------------------------------------------------------------------
class ChatRequest(BaseModel):
    conversation_id: int | None = None
    content: str
    model: str = DEFAULT_MODEL
    thinking: bool = True
    web_search: bool = False

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("消息内容不能为空")
        return value

    @field_validator("model")
    @classmethod
    def normalize_model(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("模型 ID 不能为空")
        return value


class ModelCapabilities(BaseModel):
    thinking: bool
    web_search: bool
    web_search_mode: str


class ModelOut(BaseModel):
    id: str
    name: str
    description: str
    capabilities: ModelCapabilities


class HealthOut(BaseModel):
    status: str
    database: str
    mock: bool
    version: str
