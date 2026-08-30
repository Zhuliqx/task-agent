"""llm_text 空响应重试行为测试。"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

from task_agent.llm import llm_text


class _FakeLLM:
    """按调用顺序返回预设文本的假 LLM（超出后重复最后一条）。"""

    def __init__(self, *contents: str):
        self._contents = list(contents)
        self.calls = 0

    async def ainvoke(self, prompt):
        self.calls += 1
        return SimpleNamespace(
            content=self._contents[min(self.calls - 1, len(self._contents) - 1)]
        )


def _run(coro):
    return asyncio.run(coro)


def test_llm_text_returns_content_without_retry():
    llm = _FakeLLM("答案")
    assert _run(llm_text(llm, "p")) == "答案"
    assert llm.calls == 1


def test_llm_text_retries_empty_then_succeeds():
    llm = _FakeLLM("", "  ", "答案")
    assert _run(llm_text(llm, "p")) == "答案"
    assert llm.calls == 3  # 首次 + 2 次重试


def test_llm_text_returns_empty_after_retries_exhausted():
    llm = _FakeLLM("", "", "")
    assert _run(llm_text(llm, "p")) == ""
    assert llm.calls == 3


def test_llm_text_respects_custom_retries():
    llm = _FakeLLM("", "")
    assert _run(llm_text(llm, "p", empty_retries=1)) == ""
    assert llm.calls == 2
