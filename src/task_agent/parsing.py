"""LLM 输出解析与 JSON 节点 schema（纯函数，供节点/工具/评估复用）。

从 nodes.py 拆出：nodes 只保留图节点与运行注入，解析/格式化层独立成模块，
tools.py / judge.py 不再反向 import 图节点模块的私有函数。
"""
from __future__ import annotations

import json
from typing import Any

from task_agent.executor import SOURCE_KEYS

# ---------------- JSON 节点输出 schema（供 provider 结构化输出，可选） ----------------
# 提示词、解析层与 schema 三者同形：所有 JSON 输出统一为顶层对象。

PLAN_SCHEMA: dict = {
    "type": "object",
    "required": ["subtasks"],
    "properties": {
        "subtasks": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["id", "desc"],
                "properties": {
                    "id": {"type": "string"},
                    "desc": {"type": "string"},
                },
            },
        }
    },
}

REPLAN_SCHEMA: dict = {
    "type": "object",
    "required": ["next_action", "expected_source"],
    "properties": {
        "next_action": {"type": "string"},
        "expected_source": {"type": "string", "enum": list(SOURCE_KEYS)},
    },
}

CHECK_SCHEMA: dict = {
    "type": "object",
    "required": ["done"],
    "properties": {"done": {"type": "boolean"}},
}

VERIFY_SCHEMA: dict = {
    "type": "object",
    "required": ["retry"],
    "properties": {
        "retry": {"type": "boolean"},
        "reason": {"type": "string"},
    },
}

EVAL_SCHEMA: dict = {
    "type": "object",
    "required": ["goal_attainment", "info_completeness", "hallucination", "comment"],
    "properties": {
        "goal_attainment": {"type": "number"},
        "info_completeness": {"type": "number"},
        "hallucination": {"type": "number"},
        "comment": {"type": "string"},
    },
}


# ---------------- 容错解析（纯函数，便于单测） ----------------


def jump_json(text: str) -> dict:
    """剥离代码围栏后提取第一个 JSON 对象（失败返回空 dict）。"""
    s = (text or "").strip()
    if s.startswith("```"):
        s = "\n".join(l for l in s.splitlines() if not l.strip().startswith("```"))
    try:
        begin, end = s.index("{"), s.rindex("}")
        data = json.loads(s[begin : end + 1])
        return data if isinstance(data, dict) else {}
    except (ValueError, json.JSONDecodeError):
        return {}


def parse_next_action(text: str) -> tuple[str, str]:
    """从 replan 输出解析 (next_action, expected_source)；来源非法回退 default。"""
    data = jump_json(text)
    action = str(data.get("next_action", "") or "").strip()
    source = str(data.get("expected_source", "") or "").strip().lower()
    return action, source if source in SOURCE_KEYS else "default"


def parse_done(text: str) -> bool:
    """从 check 输出解析 done。"""
    return bool(jump_json(text).get("done", False))


def _normalize_plan_items(items: list) -> list[dict]:
    """把 [{id, desc}] 规范化为内部计划结构（缺 desc 的项丢弃）。"""
    out = []
    for i, item in enumerate(items or []):
        if isinstance(item, dict) and item.get("desc"):
            out.append(
                {
                    "id": str(item.get("id") or i + 1),
                    "desc": item["desc"],
                    "status": "pending",
                    "result": "",
                }
            )
    return out


def plan_from_dict(data: dict) -> list[dict]:
    """结构化输出路径：直接消费顶层对象 {\"subtasks\": [...]}。"""
    items = data.get("subtasks")
    if not isinstance(items, list):
        return []
    return _normalize_plan_items(items)


def _load_json_fragment(text: str) -> Any:
    """直接解析；失败再剥散文包裹截取最外层 JSON 块（容错兜底）。"""
    try:
        return json.loads(text)
    except (ValueError, json.JSONDecodeError):
        pass
    for ch_open, ch_close in (("[", "]"), ("{", "}")):
        try:
            begin, end = text.index(ch_open), text.rindex(ch_close)
            return json.loads(text[begin : end + 1])
        except (ValueError, json.JSONDecodeError):
            continue
    return None


def parse_plan(text: str) -> list[dict]:
    """从 LLM 输出解析子任务：接受对象 {\"subtasks\": [...]}（新格式）
    与裸数组（旧格式兼容）；失败返回空（由下游标记为空计划）。"""
    s = text.strip()
    if s.startswith("```"):
        s = "\n".join(l for l in s.splitlines() if not l.strip().startswith("```"))
    data = _load_json_fragment(s)
    if isinstance(data, dict):
        return plan_from_dict(data)
    if isinstance(data, list):
        return _normalize_plan_items(data)
    return []


def fmt_findings(findings: list[str]) -> str:
    """把结果列表格式化为 replan/check 的上下文文本（截断）。"""
    return "\n\n".join(
        f"[{i + 1}] {f[:400]}" for i, f in enumerate(findings or [])
    )
