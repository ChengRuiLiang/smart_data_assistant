"""上下文分析节点 — pipeline 入口节点。

判断当前消息的对话类型（新话题 / 追问 / 参数微调 / 修正），必要时改写查询以消解指代和补全省略。

核心职责：
1. 从 Redis 加载历史对话和上一轮 intent_tracker
2. 用 Flash 模型判断 turn_type（四种类型）
3. 对非新话题消息，调用 _rewrite_query() 进行指代消解和省略补全
4. param_refinement/correction 时预填 matched_api 和 prev_api_params，供 slot_fill 短路使用

短路机制：param_refinement 和 correction 直接跳转到 slot_fill，跳过 intent_parse + route，
避免对"换成西南"这种消息重新做意图分类和 RAG 检索。
"""

import logging

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.agent.nodes.utils import parse_llm_json
from app.agent.state import AgentState
from app.infra.llm import get_flash_llm

logger = logging.getLogger(__name__)


# ── 结构化输出 schema ──────────────────────────────────────────────────────────


class TurnTypeResult(BaseModel):
    """对话类型判断结果，供 with_structured_output 使用。"""

    turn_type: str = Field(description="new_topic | follow_up | param_refinement | correction")


# ── 系统提示词 ─────────────────────────────────────────────────────────────────

# turn_type 分类的系统提示词
_CLASSIFY_PROMPT = """\
你是一个对话上下文分析模块。根据历史对话和上一轮查询上下文，判断当前用户消息的类型。

## 类型定义

- new_topic: 用户开始了一个全新的话题，与上一轮查询无关
- follow_up: 用户在上一轮查询的基础上进一步追问（如"按区域细分"、"还有呢"）
- param_refinement: 用户在补充或修改上一轮查询的参数（如"换成西南"、"上个月的"）
- correction: 用户在纠正之前的查询条件（如"不是华东，是华南"）

## 判断原则

1. 没有上一轮查询上下文 → new_topic
2. 消息简短且包含修改指令词（换、改成、不是、要...的）→ param_refinement 或 correction
3. 消息包含指代词（换成、改成、那个、上面的）→ param_refinement
4. 消息是全新的完整问题 → new_topic
5. 消息是对上一轮结果的追问或细化 → follow_up

请以 json 格式返回。"""

# query 改写的系统提示词
_REWRITE_PROMPT = """\
你是一个查询改写模块。根据历史对话和上一轮查询上下文，将用户的简短消息改写为完整、独立的数据查询语句。

## 规则

1. 解析指代词："换成西南" + 上一轮"查询华东区域合同" → "查询西南区域的合同"
2. 补全省略："上个月的" + 上一轮查的是"各产品销售额" → "各产品上个月的销售额"
3. 保持原意，不要添加用户没有提到的条件
4. 改写后的句子应该是一个完整、独立的数据查询请求
5. 推断查询可能涉及的业务分类

请以 json 格式返回：
{"rewritten_query": "改写后的完整查询", "category_hint": "业务分类"}"""

# 支持的业务分类列表
_REWRITE_CATEGORIES = "contract, sales, inventory, customer, finance, product, other"


# ── Helper ─────────────────────────────────────────────────────────────────────


async def _rewrite_query(
    user_query: str,
    history: list[dict],
    tracker: dict,
) -> tuple[str, str]:
    """用 Flash 模型改写用户查询，消解指代和补全省略。

    将当前用户消息、上一轮查询上下文（original_query、matched_api、api_params）
    和历史对话一起构建 prompt，调用 Flash 模型获取改写后的查询和业务分类推断。

    Args:
        user_query: 当前用户输入
        history: 最近 N 轮对话历史
        tracker: 上一轮的 intent_tracker（包含 original_query、matched_api、api_params 等）

    Returns:
        (resolved_query, category_hint) 元组
    """
    parts = [f"【当前用户消息】\n{user_query}"]

    # 上一轮的用户原始查询，帮助理解指代
    if tracker.get("original_query"):
        parts.append(f"\n【上一轮用户查询】\n{tracker['original_query']}")

    # 上一轮匹配的 API，帮助推断意图
    if tracker.get("matched_api"):
        parts.append(f"【上一轮匹配的API】\n{tracker['matched_api']}")

    # 上一轮的查询参数，帮助理解"换成XXX"的语义
    if tracker.get("api_params"):
        params_desc = ", ".join(f"{k}={v}" for k, v in tracker["api_params"].items() if v)
        if params_desc:
            parts.append(f"【上一轮查询参数】\n{params_desc}")

    # 最近对话历史，补充上下文
    if history:
        parts.append("\n【最近对话】")
        for msg in history[:4]:
            role = "用户" if msg.get("role") == "user" else "助手"
            parts.append(f"{role}: {msg.get('content', '')[:200]}")

    user_message = "\n".join(parts)

    llm = get_flash_llm()
    try:
        response = await llm.ainvoke([
            SystemMessage(content=_REWRITE_PROMPT),
            HumanMessage(content=user_message),
        ])
        content = response.content if isinstance(response.content, str) else str(response.content)
        parsed = parse_llm_json(content)
        return (
            parsed.get("rewritten_query", user_query),
            parsed.get("category_hint", ""),
        )
    except Exception as e:
        logger.warning("查询改写失败，使用原始查询: %s", e)
        return user_query, tracker.get("category_hint", "")


# ── Node ───────────────────────────────────────────────────────────────────────


async def context_resolve_node(state: AgentState) -> dict:
    """Pipeline 入口节点：判断对话类型，必要时改写查询。

    处理流程：
    1. 从 Redis 加载历史对话和上一轮 intent_tracker
    2. 无 tracker（首次对话或过期）→ 直接判定 new_topic，不做 LLM 调用
    3. 有 tracker → Flash 模型判断 turn_type
    4. new_topic → 不改写，原始 query 直接传入
    5. follow_up / param_refinement / correction → 调用 _rewrite_query 改写
    6. param_refinement / correction → 预填 matched_api + prev_api_params（短路所需）

    Returns:
        turn_type, resolved_query, category_hint, history,
        以及 param_refinement/correction 时的 matched_api, prev_api_params
    """
    conversation_id = state.get("conversation_id", "")
    user_query = state.get("user_query", "")

    # ── 1. 加载历史和追踪器 ──
    history: list[dict] = []
    tracker: dict = {}
    if conversation_id:
        try:
            from app.services.session import get_history, get_intent_tracker
            history = await get_history(conversation_id)
            tracker = await get_intent_tracker(conversation_id)
        except Exception as e:
            logger.warning("加载会话上下文失败: %s", e)

    # ── 2. 无上一轮上下文 → 直接判定新话题，跳过 LLM 调用 ──
    if not tracker or not tracker.get("matched_api"):
        logger.info("无上一轮上下文，判定为新话题")
        return {
            "turn_type": "new_topic",
            "resolved_query": user_query,
            "category_hint": "",
            "history": history,
        }

    # ── 3. 构建分类 prompt ──
    classify_parts = [f"【当前用户消息】\n{user_query}"]

    if tracker.get("original_query"):
        classify_parts.append(f"\n【上一轮用户查询】\n{tracker['original_query']}")

    if tracker.get("api_params"):
        params_desc = ", ".join(f"{k}={v}" for k, v in tracker["api_params"].items() if v)
        if params_desc:
            classify_parts.append(f"【上一轮查询参数】\n{params_desc}")

    if history:
        classify_parts.append("\n【最近对话】")
        for msg in history[:4]:
            role = "用户" if msg.get("role") == "user" else "助手"
            classify_parts.append(f"{role}: {msg.get('content', '')[:200]}")

    classify_message = "\n".join(classify_parts)

    # ── 4. Flash 模型判断 turn_type ──
    llm = get_flash_llm()
    turn_type = "new_topic"

    try:
        # 优先使用结构化输出
        structured_llm = llm.with_structured_output(TurnTypeResult, method="json_mode")
        result: TurnTypeResult = await structured_llm.ainvoke([
            SystemMessage(content=_CLASSIFY_PROMPT),
            HumanMessage(content=classify_message),
        ])
        turn_type = result.turn_type
    except Exception:
        # 降级：手动 JSON 解析
        try:
            response = await llm.ainvoke([
                SystemMessage(content=_CLASSIFY_PROMPT),
                HumanMessage(content=classify_message),
            ])
            content = response.content if isinstance(response.content, str) else str(response.content)
            parsed = parse_llm_json(content)
            turn_type = parsed.get("turn_type", "new_topic")
        except Exception as e:
            logger.warning("对话类型判断失败: %s", e)

    logger.info("对话类型: %s (query=%s)", turn_type, user_query[:50])

    # ── 5. 新话题不做改写 ──
    if turn_type == "new_topic":
        return {
            "turn_type": "new_topic",
            "resolved_query": user_query,
            "category_hint": "",
            "history": history,
        }

    # ── 6. 非新话题：改写查询 ──
    resolved_query, category_hint = await _rewrite_query(user_query, history, tracker)
    logger.info("查询改写: %s → %s", user_query[:50], resolved_query[:50])

    result: dict = {
        "turn_type": turn_type,
        "resolved_query": resolved_query,
        "category_hint": category_hint,
        "history": history,
    }

    # ── 7. 参数微调/修正：预填上一轮 API 信息，供 slot_fill 直接使用 ──
    if turn_type in ("param_refinement", "correction"):
        result["matched_api"] = tracker.get("matched_api", "")
        result["prev_api_params"] = tracker.get("api_params", {})

    return result
