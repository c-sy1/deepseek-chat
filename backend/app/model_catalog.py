"""模型目录：前端可选项与后端能力判断的唯一来源。"""
from __future__ import annotations

from dataclasses import dataclass

from .config import get_settings

WEB_SEARCH_MODE_NATIVE = "native"
WEB_SEARCH_MODE_RAG = "rag_fallback"


@dataclass(frozen=True)
class ModelSpec:
    id: str
    name: str
    description: str
    thinking: bool
    web_search: bool
    web_search_mode: str
    short_label: str

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "capabilities": {
                "thinking": self.thinking,
                "web_search": self.web_search,
                "web_search_mode": self.web_search_mode,
            },
        }


def get_model_catalog() -> list[ModelSpec]:
    settings = get_settings()
    return [
        ModelSpec(
            id=settings.flash_model_id,
            name="DeepSeek V4.1 Flash",
            description="极速响应，日常问答与联网搜索首选",
            thinking=True,
            web_search=True,
            web_search_mode=WEB_SEARCH_MODE_NATIVE,
            short_label="Flash",
        ),
        ModelSpec(
            id=settings.pro_model_id,
            name="DeepSeek V4 Pro",
            description="旗舰推理，复杂分析、长文与代码任务",
            thinking=True,
            web_search=True,
            web_search_mode=WEB_SEARCH_MODE_RAG,
            short_label="V4 Pro",
        ),
    ]


def get_model_spec(model_id: str) -> ModelSpec | None:
    for spec in get_model_catalog():
        if spec.id == model_id:
            return spec
    return None


def default_model_id() -> str:
    return get_model_catalog()[0].id
