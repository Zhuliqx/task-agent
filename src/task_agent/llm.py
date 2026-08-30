"""LLM 最小协议与文本抽取工具（不绑定具体厂商 SDK）。"""
from __future__ import annotations

from typing import Any, Callable, Protocol


class LLM(Protocol):
    """宿主/默认实现只需提供 async ainvoke(prompt) -> 带 .content 的响应。"""

    async def ainvoke(self, prompt: str) -> Any: ...


LLMFactory = Callable[[], LLM]


async def llm_text(llm: LLM, prompt: str, empty_retries: int = 2) -> str:
    """单次 LLM 调用并抽取文本；失败直接抛异常（由节点级 retry/error_handler 处理）。

    空/纯空白响应视为瞬时失败（上游 LLM 偶发空内容），重试 ``empty_retries`` 次；
    重试耗尽仍为空则返回空串，由上层解析/降级逻辑决定语义（如 replan 的空
    ``next_action`` 被当作"无下一步"）。
    """
    last = ""
    for _ in range(empty_retries + 1):
        resp = await llm.ainvoke(prompt)
        text = resp.content if isinstance(resp.content, str) else str(resp.content)
        if text and text.strip():
            return text
        last = text
    return last
