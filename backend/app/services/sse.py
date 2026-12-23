"""SSE 帧编码与事件透传工具。"""
from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

PING_FRAME = ": ping\n\n"
PING = "__ping__"


def sse_frame(event: str, data: dict[str, Any]) -> str:
    """按 `event: <type>\\ndata: <JSON>\\n\\n` 编码，中文不转义。"""
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f"event: {event}\ndata: {payload}\n\n"


async def iter_with_heartbeat(
    source: AsyncIterator[dict[str, Any]], interval: float = 15.0
) -> AsyncIterator[dict[str, Any] | None]:
    """透传上游事件；空闲超过 interval 秒时产出 None 作为心跳信号。

    使用 asyncio.wait 而不是 wait_for，避免超时取消上游流。
    """
    pending: asyncio.Task | None = None
    try:
        while True:
            if pending is None:
                pending = asyncio.ensure_future(source.__anext__())
            done, _ = await asyncio.wait({pending}, timeout=interval)
            if not done:
                yield None
                continue
            task, pending = pending, None
            try:
                yield task.result()
            except StopAsyncIteration:
                return
    finally:
        if pending is not None and not pending.done():
            pending.cancel()
