# Changelog

## Unreleased（0.1.3 开发中）

- 新能力：JSON 节点结构化输出优先。LLM 可选实现 `JSONLLM.ainvoke_json(prompt, schema=None)`，
  plan/replan/check/verify/judge/工具调用在 provider 支持时直接消费原生 JSON；
  未实现/失败自动降级「自由文本 + 容错解析」，且 JSON 路径只尝试一次（避免坏模式
  重复烧调用）。
- 变更：提示词统一输出 **JSON 对象**（plan 由裸数组改为 `{"subtasks": [...]}`）；
  解析层兼容旧裸数组（历史存档/无 JSON 能力 LLM 不受影响）。
- 重构：JSON schema 与容错解析拆到新模块 `parsing.py`（nodes 只保留节点与 Runtime，
  tools/judge 不再反向 import 节点模块私有函数）；`memory.tokenize()` 公开供宿主复用。
- 测试：新增 JSONLLM/llm_out 降级、结构化节点/工具/评估路径与对象格式解析单测，
  单测总数 87 → 101。

## 0.1.2（2026-08-30，已发布 PyPI）

- 修复：LLM 空/纯空白响应被误判为“任务已完成”，导致 replan 提前结束、跳过执行。
  `llm_text` 现对空响应自动重试（默认 2 次），重试耗尽仍为空才交给解析层
  （避免把上游偶发空内容当作合法的空 `next_action`）。
- 修复：replan 输出**非 JSON**（如“无法完成”等散文）也会被解析为空动作而提前结束。
  `replan_node` 新增解析级重试（`TaskAgentConfig.replan_retries`，默认 1 次），
  空响应与非 JSON 输出统一兜底：重试耗尽仍无动作才按“无下一步”结束。
- 事件语义修正：首次进入 replan 节点发 `plan`（初始规划），后续轮次才发 `replan`，
  前端轨迹第一步显示“开始规划”而非“重新规划”。
- 新增 `llm_text` 空响应重试单测 + replan 级回归测试（空响应/非 JSON → 重试 →
  正常执行；持续异常 → 按设计结束）。

## 0.1.1（2026-08-30）

- README 增加 PyPI / Python / CI / License 徽章；安装与发布章节适配 PyPI 渲染
- 新增 PEP 561 `py.typed` 类型标记（`[tool.setuptools.package-data]` 已配置）
- 新增 `.github/workflows/publish.yml`：打 `v*` 标签自动构建并发布 PyPI
  （未配置 `PYPI_API_TOKEN` 时跳过发布，不失败）
- 首次验证「标签 → 自动发布」全链路（本版本由 CI 自动发布）

## 0.1.0（2026-08-30）

首个可安装版本（已发布 TestPyPI 与正式 PyPI：`agentchat-task-agent`，2026-08-30）。

**引擎**
- fixed / replan 双模式；plan → execute → check → verify → final 节点流
- 节点级 HITL（interrupt / Command resume，proceed/edit/skip），无 checkpointer 自动降级
- verify 自检重试、`retry_policy` + `timeout` + `error_handler` 节点容错
- Time Travel（`list_task_history` + `checkpoint_id` 分叉/重放）；findings reducer

**深度工程化**
- 事件流回调 `on_event`（plan/replan/execute/check/verify/hitl/final）
- findings 压缩 `findings_budget`（历史压缩进 `findings_summary`）
- 任务级质量评估 `task_agent.judge`（LLM-judge：目标达成 / 信息完整 / 幻觉）
- 容错混沌测试（执行器随机失败 / 永久失败 / LLM 永久失败均收敛）
- 基准 `benchmarks/bench_task_agent.py`（fixed vs replan，含 LLM-judge）

**广度**
- `ToolCallingExecutor` + 内置工具（calculator / current_time / random_number，零依赖）
- CLI `task-agent`（run / demo，支持 --llm / --tools / --memory / --event / --json）
- 跨任务记忆 `TaskMemory` / `InMemoryMemory`（引擎侧召回 + 沉淀）
- 可观测 `telemetry`（Langfuse span，缺依赖自动降级）

**宿主集成（Agentchat）**
- 适配器注入记忆（Postgres Store）与事件透传；新增 SSE 端点 `/api/agent-tasks/run/stream`
- 宿主评估脚本 `backend/scripts/eval_task_agent.py`（位于 Agentchat 主仓库）
- 修复：空答案不再触发 verify 无限循环；执行器对 supervisor 空响应重试一次、正确处理 HITL
  中断；新增 `TASK_AGENT_MAX_STEPS` 配置（默认 8）
- 宿主评估实测（DeepSeek，2026-08-30）：计算类任务受上游偶发空响应影响不稳定——
  稳定通过示例「最小公倍数」judge 1.0/1.0/0.0；建议重跑或作为方法演示而非固定基线

## 版本策略

改动后：`pyproject.toml` bump 版本 → 更新本文件 → `python -m build` → 上传对应仓库
（TestPyPI 先测，正式 PyPI 用项目级令牌）。

正式发布 PyPI 后：Agentchat 主仓库 `backend/requirements.txt` 依赖改为
`agentchat-task-agent>=0.1.0`；发布动作可打 `v*` 标签触发
`.github/workflows/publish.yml`（需配置 `PYPI_API_TOKEN` secret）。
