"""联网搜索：V4 Pro 的降级检索（RAG Fallback）。"""
from __future__ import annotations

import logging
from typing import Any

import httpx

from ..config import get_settings

logger = logging.getLogger(__name__)

MOCK_SOURCES: list[dict[str, Any]] = [
    {
        "title": "Server-Sent Events 规范（WHATWG）",
        "url": "https://html.spec.whatwg.org/multipage/server-sent-events.html",
        "snippet": "EventSource 以 text/event-stream 接收服务端单向事件流，支持自动重连与自定义事件名。",
        "site_name": "whatwg.org",
        "published_at": "2026-11-02",
    },
    {
        "title": "DeepSeek 开放平台：深度思考与联网搜索",
        "url": "https://api-docs.deepseek.com/zh-cn/guides/reasoning",
        "snippet": "开启 thinking 后模型先输出 reasoning_content 思维链，再输出正式回答。",
        "site_name": "api-docs.deepseek.com",
        "published_at": "2026-12-01",
    },
]


def _normalize(raw: dict[str, Any]) -> dict[str, Any]:
    """把上游搜索结果整理为统一 Source 结构，缺省字段为 None。"""
    return {
        "title": raw.get("title") or raw.get("name"),
        "url": raw.get("url") or raw.get("link"),
        "snippet": raw.get("summary") or raw.get("snippet") or raw.get("content"),
        "site_name": raw.get("site_name") or raw.get("site"),
        "published_at": raw.get("published_at") or raw.get("date"),
    }


async def search_web(query: str, question: str) -> list[dict[str, Any]]:
    """调用 DeepSeek Search API 检索网页资料。失败时抛出异常由调用方降级处理。"""
    settings = get_settings()
    if settings.deepseek_mock:
        return MOCK_SOURCES[: settings.deepseek_search_count]

    url = f"{settings.deepseek_base_url.rstrip('/')}/v1/tools/search"
    headers = {"Authorization": f"Bearer {settings.deepseek_api_key}"}
    body = {
        "query": query,
        "count": settings.deepseek_search_count,
        "ori_question": question,
        "need_content": False,
    }
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(url, headers=headers, json=body)
        response.raise_for_status()
        data = response.json()

    items = data.get("results") or data.get("data") or []
    sources = [_normalize(item) for item in items if isinstance(item, dict)]
    return [source for source in sources if source.get("url")][: settings.deepseek_search_count]


def build_rag_system_message(sources: list[dict[str, Any]]) -> str:
    """把检索结果整理成注入用的系统消息。"""
    lines = [
        "以下是针对用户问题检索到的实时网页资料。请优先结合资料回答，"
        "在引用处使用 [编号] 标注来源；资料不足时明确说明。",
    ]
    for index, source in enumerate(sources, start=1):
        lines.append(
            f"[{index}] 标题：{source.get('title') or '未知'} ｜ "
            f"来源：{source.get('site_name') or '未知'} ｜ "
            f"日期：{source.get('published_at') or '未知'} ｜ "
            f"URL：{source.get('url') or ''}"
        )
        if source.get("snippet"):
            lines.append(f"摘要：{source['snippet']}")
    return "\n".join(lines)
