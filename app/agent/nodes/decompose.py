"""任务分解节点 — 将复杂查询拆分为 2-3 个可独立执行的子任务。

当 intent_parse 判定用户查询为 complex 时进入此节点。
使用主模型（非 Flash）进行拆解，因为需要更强的推理能力。

拆解规则：
- 每个子任务对应一次独立的 API 调用
- 子任务之间不应有强数据依赖（可并行执行）
- 数量上限 3 个
- 每个子任务包含 query（自然语言描述）、api_hint（辅助 RAG 匹配的关键词）、depends_on（依赖索引）
"""

import logging

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.agent.nodes.utils import parse_llm_json
from app.agent.state import AgentState
from app.infra.llm import get_llm

logger = logging.getLogger(__name__)

# 子任务数量上限，超过此值降级为 simple 意图
MAX_SUB_TASKS = 3


# ── 结构化输出 schema ──────────────────────────────────────────────────────────


class SubTask(BaseModel):
    """单个子任务定义。"""

    query: str = Field(description="子任务的自然语言描述")
    api_hint: str = Field(description="提示词，帮助RAG匹配到正确的API")
    depends_on: list[int] = Field(default_factory=list, description="依赖的前置子任务索引")


class DecomposeResult(BaseModel):
    """任务分解结果。"""

    sufficient: bool = Field(description="是否可以拆解为子任务")
    reason: str = Field(default="", description="拆解/不拆解的原因")
    sub_tasks: list[SubTask] = Field(default_factory=list)


# ── 系统提示词 ─────────────────────────────────────────────────────────────────
# 注意：Dashscope/Qwen 的 json_mode 要求 prompt 中包含 "json" 关键词

_SYSTEM_PROMPT = """\
你是一个数据查询助手的任务分解模块。当用户的查询涉及多个维度或需要多步查询时，将其拆解为2-3个子任务。

## 拆解规则

1. 每个子任务应对应一次独立的API调用
2. 子任务数量限制在2-3个，不能超过3个
3. 子任务之间不应有强数据依赖（后一个不能必须依赖前一个的查询结果）
4. 每个子任务的描述应足够清晰，能独立用于RAG检索匹配API

## 依赖关系

- depends_on = [] 表示无依赖，可并行执行
- depends_on = [0] 表示依赖第1个子任务（索引从0开始）
- 允许的依赖类型：仅参考性依赖（如"用相同的条件"），而非数据依赖

## 允许拆解的场景

✓ "各产品销售额和库存一起看" → 查销售 + 查库存
✓ "本月销售对比上月" → 查本月销售 + 查上月销售
✓ "客户A的订单和欠款" → 查订单 + 查应收账款

## 不允许拆解的场景（sufficient=false）

✗ 涉及4个以上子任务 → 无法拆解
✗ 子任务之间有强数据依赖 → 无法拆解
✗ 用户问题其实只是简单查询 → 无需拆解

请以 json 格式返回。"""


# ── Helpers ────────────────────────────────────────────────────────────────────


def _validate_sub_tasks(sub_tasks: list[dict]) -> tuple[list[dict], str | None]:
    """校验 LLM 返回的子任务列表，确保合法可执行。

    校验规则：
    - 数量 > 0 且 ≤ MAX_SUB_TASKS
    - 依赖索引只能引用前面的任务（不能前向依赖）
    - 依赖索引不能为负数
    - 每个子任务的 query 不能为空

    Returns:
        (有效子任务列表, 错误信息)。错误信息非空时表示校验失败。
    """
    if len(sub_tasks) == 0:
        return [], "无有效子任务"

    if len(sub_tasks) > MAX_SUB_TASKS:
        return [], f"子任务数量 {len(sub_tasks)} 超过上限 {MAX_SUB_TASKS}"

    # 校验依赖关系：只允许引用前面的任务
    for i, task in enumerate(sub_tasks):
        deps = task.get("depends_on", [])
        for dep_idx in deps:
            if dep_idx >= i:
                return [], f"子任务 {i} 依赖尚未执行的子任务 {dep_idx}（只能依赖前面的任务）"
            if dep_idx < 0:
                return [], f"子任务 {i} 的依赖索引 {dep_idx} 无效"

    # 校验 query 不为空
    for i, task in enumerate(sub_tasks):
        if not task.get("query", "").strip():
            return [], f"子任务 {i} 的query为空"

    return sub_tasks, None


# ── Node ───────────────────────────────────────────────────────────────────────


async def decompose_node(state: AgentState) -> dict:
    """复杂意图分解：调用主模型将查询拆分为 2-3 个子任务。

    处理流程：
    1. 构建包含历史对话的 prompt
    2. 主模型 + structured_output 进行拆解
    3. 失败时降级为原始调用 + 手动 JSON 解析
    4. LLM 判断 sufficient=false → 降级为 simple 意图（不拆解）
    5. 校验子任务合法性和依赖关系
    6. 校验失败 → 降级为 simple 意图

    Returns:
        sub_tasks: 子任务列表（成功时）或空列表（降级时）
        intent: 降级时改为 "simple"
    """
    user_query = state.get("user_query", "")
    history = state.get("history", [])

    # 构建包含历史的 prompt
    parts = []
    if history:
        parts.append("【历史对话】")
        for msg in reversed(history[:6]):
            role = "用户" if msg.get("role") == "user" else "助手"
            parts.append(f"{role}: {msg.get('content', '')[:200]}")
        parts.append("")

    parts.append(f"【用户问题】\n{user_query}")
    user_message = "\n".join(parts)

    llm = get_llm()

    try:
        # 优先使用结构化输出
        structured_llm = llm.with_structured_output(DecomposeResult, method="json_mode")
        result: DecomposeResult = await structured_llm.ainvoke([
            SystemMessage(content=_SYSTEM_PROMPT),
            HumanMessage(content=user_message),
        ])
        result_dict = result.model_dump()
    except Exception:
        # 降级：手动 JSON 解析
        try:
            response = await llm.ainvoke([
                SystemMessage(content=_SYSTEM_PROMPT),
                HumanMessage(content=user_message),
            ])
            content = response.content if isinstance(response.content, str) else str(response.content)
            result_dict = parse_llm_json(content)
        except Exception as e:
            logger.error("任务分解LLM调用失败: %s", e)
            return {
                "sub_tasks": [],
                "intent": "simple",
                "errors": [f"任务分解失败: {e}"],
            }

    # LLM 判断无需拆解 → 降级为 simple
    if not result_dict.get("sufficient", False):
        logger.info("LLM判断无需拆解: %s", result_dict.get("reason", ""))
        return {
            "sub_tasks": [],
            "intent": "simple",
        }

    # 校验子任务合法性和依赖关系
    sub_tasks = result_dict.get("sub_tasks", [])
    valid_tasks, error = _validate_sub_tasks(sub_tasks)

    if error:
        logger.warning("子任务校验失败: %s，降级为简单意图", error)
        return {
            "sub_tasks": [],
            "intent": "simple",
            "errors": [f"任务拆解校验失败: {error}"],
        }

    logger.info("任务分解成功，共 %d 个子任务", len(valid_tasks))

    return {
        "sub_tasks": valid_tasks,
    }
