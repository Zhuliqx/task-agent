"""llm_text 空响应重试行为测试。"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

from task_agent.llm import llm_out, llm_text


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


class _JSONCapableLLM:
    """带可选 ainvoke_json 的假 LLM（可注入失败/空对象）。"""

    def __init__(self, data=None, json_error=None, text="文本兜底"):
        self._data = data
        self._json_error = json_error
        self._text = text
        self.json_calls = 0
        self.text_calls = 0

    async def ainvoke(self, prompt):
        self.text_calls += 1
        return SimpleNamespace(content=self._text)

    async def ainvoke_json(self, prompt, schema=None):
        self.json_calls += 1
        if self._json_error is not None:
            raise self._json_error
        return self._data


def test_llm_out_prefers_json_capability():
    llm = _JSONCapableLLM(data={"done": True})
    assert _run(llm_out(llm, "p")) == {"done": True}
    assert llm.json_calls == 1 and llm.text_calls == 0


def test_llm_out_falls_back_to_text_when_json_fails():
    llm = _JSONCapableLLM(data=None, json_error=RuntimeError("no json"))
    assert _run(llm_out(llm, "p")) == "文本兜底"
    assert llm.json_calls == 1  # JSON 路径单次尝试即降级（避免坏模式重复烧调用）
    assert llm.text_calls == 1  # 文本路径首次非空即返回


def test_llm_out_empty_json_object_goes_to_text():
    llm = _JSONCapableLLM(data={}, text="兜底文本")
    assert _run(llm_out(llm, "p")) == "兜底文本"
    assert llm.json_calls == 1


def test_llm_out_all_empty_returns_none():
    llm = _JSONCapableLLM(data=None, text="")
    assert _run(llm_out(llm, "p")) is None
    assert llm.json_calls == 1 and llm.text_calls == 3  # 文本路径空响应重试耗尽


def test_llm_out_without_json_capability_returns_text():
    llm = _FakeLLM("普通文本")
    assert _run(llm_out(llm, "p")) == "普通文本"
