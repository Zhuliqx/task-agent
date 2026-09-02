"""LLM 最小协议与文本抽取工具（不绑定具体厂商 SDK）。"""
from __future__ import annotations

from typing import Any, Callable, Protocol


class LLM(Protocol):
    """宿主/默认实现只需提供 async ainvoke(prompt) -> 带 .content 的响应。"""

    async def ainvoke(self, prompt: str) -> Any: ...


class JSONLLM(Protocol):
    """可选能力：provider 原生 JSON 输出（结构化输出优先）。

    引擎通过 ``getattr(llm, "ainvoke_json", None)`` 探测，不实现时自动降级为
    「自由文本 + 容错解析」。实现方约定：成功返回 dict；任何失败（provider 不支持 /
    超时 / 输出非法）返回 None，由引擎层负责降级（文本兜底 / 节点级重试）。
    """

    async def ainvoke_json(self, prompt: str, schema: dict | None = None) -> dict | None: ...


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


async def llm_out(
    llm: LLM,
    prompt: str,
    schema: dict | None = None,
    empty_retries: int = 2,
) -> dict | str | None:
    """结构化优先的 LLM 调用（JSON 节点统一入口）。

    返回三种结果，由调用方按语义处理：
    - ``dict``：provider 原生 JSON 成功（``ainvoke_json`` 返回的合法对象）；
    - ``str``：无 JSON 能力或 JSON 路径失败后的自由文本兜底（保留空响应重试）；
    - ``None``：两者都无有效输出（按“无输出”语义降级，如 replan 判 done）。

    仅当实现方提供 ``ainvoke_json`` 时走结构化路径，且**只尝试一次**：JSON 模式
    失败多为确定性原因（provider 不支持 / 模型无视约束输出散文），重复重试只会
    放大调用成本；偶发空响应交给文本路径 ``llm_text`` 的既有重试语义兜底。
    空 dict 不算有效结果（所有 JSON 节点都需要带字段的对象），同样走文本兜底。
    """
    json_fn = getattr(llm, "ainvoke_json", None)
    if json_fn is not None:
        try:
            data = await json_fn(prompt, schema)
        except Exception:  # noqa: BLE001 - 结构化失败 → 文本兜底
            data = None
        if isinstance(data, dict) and data:
            return data
    text = await llm_text(llm, prompt, empty_retries=empty_retries)
    return text.strip() if text and text.strip() else None
