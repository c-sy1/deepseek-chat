"""DeepSeek 上游适配器：把不同模型的差异屏蔽为统一的标准化事件。"""
from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any

import httpx

from ..config import get_settings
from ..model_catalog import WEB_SEARCH_MODE_RAG, ModelSpec, get_model_spec
from .search import build_rag_system_message, search_web

logger = logging.getLogger(__name__)

MOCK_CHUNK_DELAY = 0.02
MOCK_CHUNK_SIZE = 12


class DeepSeekError(Exception):
    """对外统一的模型服务错误。"""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


_STATUS_MAP: dict[int, tuple[str, str]] = {
    400: ("upstream_bad_request", "请求参数异常，请检查后重试"),
    401: ("upstream_auth", "DeepSeek 鉴权失败，请检查 API Key"),
    402: ("upstream_balance", "DeepSeek 账户余额不足"),
    429: ("upstream_rate_limit", "请求过于频繁，请稍后再试"),
}


def _map_status(status_code: int) -> DeepSeekError:
    code, message = _STATUS_MAP.get(status_code, ("upstream_unavailable", "模型服务暂时不可用，请稍后重试"))
    return DeepSeekError(code, message)


def build_system_prompt() -> str:
    today = datetime.now().strftime("%Y-%m-%d")
    return (
        f"你是 DeepSeek 助手，当前日期为 {today}。"
        "请使用简体中文回答，输出 GitHub Flavored Markdown（可用标题、列表、表格、代码块，代码块标注语言）。"
        "回答要准确、结构化、不编造；引用联网资料时在句末使用 [编号] 标注来源。"
    )


def _event(kind: str, **payload: Any) -> dict[str, Any]:
    return {"kind": kind, **payload}


def _build_payload(
    messages: list[dict[str, str]],
    spec: ModelSpec,
    thinking: bool,
    web_search: bool,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": spec.id,
        "messages": messages,
        "stream": True,
        "stream_options": {"include_usage": True},
        "thinking": {"type": "enabled" if thinking else "disabled"},
    }
    if thinking:
        payload["reasoning_effort"] = "high"
    if web_search and spec.web_search_mode != WEB_SEARCH_MODE_RAG:
        payload["tools"] = [{"type": "deepseek_web_search"}, {"type": "deepseek_read_url"}]
    return payload


def _mock_answer(question: str) -> str:
    return f"""## 关于「{question}」

下面是 Mock 模式生成的演示回答，用于在没有 API Key 时联调前端渲染效果。

### 要点

1. **流式输出**：后端以 SSE 逐段推送增量，前端边收边渲染。
2. **深度思考**：思维链与正式回答分区展示，折叠面板可展开。
3. **联网搜索**：命中搜索后展示来源卡片，正文用 `[1]` 形式标注。

### 对比

| 维度 | SSE | WebSocket |
| --- | --- | --- |
| 方向 | 服务端 → 客户端 | 双向 |
| 协议 | HTTP/1.1 文本流 | 独立协议升级 |
| 适用 | 大模型逐字输出 | 实时双向协作 |

### 示例代码

```python
async def stream_chat(prompt: str):
    async for chunk in client.stream(prompt):
        yield chunk
```

> 提示：把 `DEEPSEEK_MOCK` 设为 `false` 并配置 `DEEPSEEK_API_KEY` 即可接入真实模型。
"""


async def _emit_text(text: str, kind: str) -> AsyncIterator[dict[str, Any]]:
    for start in range(0, len(text), MOCK_CHUNK_SIZE):
        await asyncio.sleep(MOCK_CHUNK_DELAY)
        yield _event(kind, delta=text[start : start + MOCK_CHUNK_SIZE])


async def _mock_stream(
    question: str, thinking: bool, web_search: bool
) -> AsyncIterator[dict[str, Any]]:
    if thinking:
        reasoning = (
            "用户的问题是：" + question + "。我先拆解需求，确认要覆盖流式输出、深度思考与联网搜索三个能力，"
            "再组织成结构化的 Markdown 回答，避免遗漏关键信息。"
        )
        async for event in _emit_text(reasoning, "thinking"):
            yield event
        yield _event("search", type="step_reasoning_done", step=1)

    if web_search:
        from .search import MOCK_SOURCES

        yield _event("search", type="search_started", queries=[question])
        await asyncio.sleep(0.2)
        yield _event("search", type="search_completed", sources=MOCK_SOURCES)

    async for event in _emit_text(_mock_answer(question), "content"):
        yield event

    yield _event(
        "meta",
        usage={"prompt_tokens": 128, "completion_tokens": 256, "total_tokens": 384},
        finish_reason="stop",
        citations=[],
        sources=[],
    )


async def _real_stream(
    messages: list[dict[str, str]],
    spec: ModelSpec,
    thinking: bool,
    web_search: bool,
) -> AsyncIterator[dict[str, Any]]:
    settings = get_settings()
    if not settings.deepseek_api_key:
        raise DeepSeekError("not_configured", "服务端未配置 DeepSeek API Key，请联系管理员")

    url = f"{settings.deepseek_base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.deepseek_api_key}",
        "Content-Type": "application/json",
    }
    payload = _build_payload(messages, spec, thinking, web_search)

    citations: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    usage: dict[str, Any] | None = None
    finish_reason: str | None = None

    async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
        async with client.stream("POST", url, headers=headers, json=payload) as response:
            if response.status_code >= 400:
                body = (await response.aread()).decode("utf-8", "ignore")[:500]
                logger.warning("上游返回 %s：%s", response.status_code, body)
                raise _map_status(response.status_code)

            async for line in response.aiter_lines():
                line = line.strip()
                if not line or line.startswith(":") or not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                except json.JSONDecodeError:
                    logger.warning("上游返回了无法解析的分片：%s", data[:200])
                    continue

                if chunk.get("usage"):
                    usage = chunk["usage"]

                for choice in chunk.get("choices") or []:
                    finish_reason = choice.get("finish_reason") or finish_reason
                    tool_event = choice.get("server_tool_event")
                    if isinstance(tool_event, dict):
                        yield _event("search", **tool_event)
                        call = tool_event.get("call") or {}
                        for source in call.get("sources") or []:
                            if isinstance(source, dict):
                                sources.append(source)
                    delta = choice.get("delta") or {}
                    reasoning = delta.get("reasoning_content")
                    if reasoning:
                        yield _event("thinking", delta=reasoning)
                    content = delta.get("content")
                    if content:
                        yield _event("content", delta=content)
                    for annotation in delta.get("annotations") or []:
                        if isinstance(annotation, dict):
                            citations.append(annotation)

    if finish_reason == "content_filter":
        raise DeepSeekError("content_filtered", "回答因内容安全策略被拦截")

    yield _event(
        "meta",
        usage=usage,
        finish_reason=finish_reason,
        citations=citations,
        sources=sources,
    )


async def stream_chat(
    history: list[dict[str, str]],
    *,
    question: str,
    model_id: str,
    thinking: bool,
    web_search: bool,
) -> AsyncIterator[dict[str, Any]]:
    """统一的对话流：产出 thinking / content / search / meta 四类事件。"""
    settings = get_settings()
    spec = get_model_spec(model_id)
    if spec is None:
        raise DeepSeekError("invalid_model", "不支持的模型")

    messages: list[dict[str, str]] = [{"role": "system", "content": build_system_prompt()}]
    messages.extend(history)
    user_message = {"role": "user", "content": question}

    if settings.deepseek_mock:
        if web_search and spec.web_search_mode == WEB_SEARCH_MODE_RAG:
            from .search import MOCK_SOURCES

            yield _event("search", type="search_started", queries=[question])
            await asyncio.sleep(0.15)
            yield _event("search", type="search_completed", sources=MOCK_SOURCES)
        async for event in _mock_stream(question, thinking, web_search):
            yield event
        return

    if web_search and spec.web_search_mode == WEB_SEARCH_MODE_RAG:
        # V4 Pro 不支持原生工具调用，改为后端检索 + 上下文注入
        yield _event("search", type="search_started", queries=[question])
        try:
            found = await search_web(question, question)
        except Exception as exc:  # noqa: BLE001 - 检索失败不阻断对话
            logger.warning("降级搜索失败：%s", exc.__class__.__name__)
            yield _event("search", type="search_failed", message="联网检索暂时不可用，将基于模型自身知识回答")
            messages.append(
                {
                    "role": "system",
                    "content": "本次联网检索不可用，请在回答开头说明联网检索暂不可用，并基于自身知识回答。",
                }
            )
        else:
            yield _event("search", type="search_completed", sources=found)
            if found:
                messages.append({"role": "system", "content": build_rag_system_message(found)})

    messages.append(user_message)

    async for event in _real_stream(messages, spec, thinking, web_search):
        yield event
