"""意图解析节点 — 轻量级意图分类。

使用 Flash 模型将用户消息分为四种意图类型：
- general：非数据查询（闲聊、打招呼、功能询问），直接走 general_reply
- simple：单个 API 即可回答的数据查询，走 route → slot_fill → execute → answer
- complex：需要多个 API 协同的查询，走 decompose → route → slot_fill → execute → synthesize
- ambiguous：提到了数据但过于模糊，走 clarify 追问

设计要点：
- 使用 Flash 模型（低成本、低延迟），不使用主模型
- 优先使用 with_structured_output(method="json_mode")，失败时降级为手动 JSON 解析
- 复用 context_resolve 已加载的 history，避免重复 Redis 读取
"""

import logging

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.agent.nodes.utils import parse_llm_json
from app.agent.state import AgentState
from app.infra.llm import get_flash_llm
from app.services.session import get_history

logger = logging.getLogger(__name__)


# ── 结构化输出 schema ──────────────────────────────────────────────────────────


class IntentResult(BaseModel):
    """意图分类结果，供 with_structured_output 使用。"""

    intent: str = Field(description="general / simple / complex / ambiguous")


# ── 系统提示词 ─────────────────────────────────────────────────────────────────
# 注意：Dashscope/Qwen 的 json_mode 要求 prompt 中包含 "json" 关键词，否则返回 400 错误

_SYSTEM_PROMPT = """\
你是一个数据查询助手的意图分类模块。判断用户消息属于哪种类型：

- general：非数据查询，包括闲聊、打招呼、询问助手功能、与业务数据无关的问题（如"你好"、"你是谁"、"帮我写个邮件"、"今天天气"）
- simple：与业务数据相关的查询，可以由单个API回答（如"各产品销售额"、"库存还剩多少"）
- complex：与业务数据相关的查询，需要多个API协同回答（如"各产品销售额和库存一起看"、"本月对比上月销售"）
- ambiguous：提到了数据但过于模糊，无法判断要查什么（如"帮我看看"、"查一下"、"看看数据"）

判断原则：
1. 默认倾向 general — 除非明确涉及业务数据查询
2. 只要涉及具体业务数据（销售、库存、客户、财务等），就归为 simple 或 complex
3. 纯社交/通用问答 → general

只返回意图类型即可。请以 json 格式返回。"""


# ── Helper ─────────────────────────────────────────────────────────────────────


def _build_user_message(query: str, history: list[dict]) -> str:
    """构建发送给 LLM 的用户消息，包含历史对话作为上下文。

    取最近 6 条历史消息（倒序），帮助理解跨轮指代。
    每条消息截断到 200 字符，控制 prompt 长度。
    """
    parts = []

    if history:
        parts.append("【历史对话】")
        for msg in reversed(history[:6]):
            role = "用户" if msg.get("role") == "user" else "助手"
            parts.append(f"{role}: {msg.get('content', '')[:200]}")
        parts.append("")

    parts.append(f"【当前用户问题】\n{query}")
    return "\n".join(parts)


# ── Node ───────────────────────────────────────────────────────────────────────


async def intent_parse_node(state: AgentState) -> dict:
    """轻量意图分类节点。

    处理流程：
    1. 优先使用 context_resolve 已加载的 history，避免重复 Redis 读取
    2. Flash 模型 + structured_output 进行意图分类
    3. 失败时降级为原始 LLM 调用 + 手动 JSON 解析
    4. 全部失败时默认为 general（安全降级）
    5. 将用户消息记录到 Redis 历史中

    Returns:
        intent: 意图分类结果
        history: 对话历史（传递给下游节点）
    """
    conversation_id = state.get("conversation_id", "")
    user_query = state.get("user_query", "")

    # 使用 context_resolve 改写后的查询（已消解指代、补全省略），
    # 如"你再查一下" → "查询华北上个月的销售额"。改写失败时回退到原始 user_query
    resolved_query = state.get("resolved_query", "") or user_query

    # 优先使用 context_resolve 已加载的 history，避免重复 Redis 读取
    history = state.get("history", [])
    if not history and conversation_id:
        try:
            history = await get_history(conversation_id)
        except Exception as e:
            logger.warning("加载历史失败: %s", e)

    user_message = _build_user_message(resolved_query, history)
    llm = get_flash_llm()

    try:
        # 优先使用结构化输出（更可靠的 JSON 格式）
        structured_llm = llm.with_structured_output(IntentResult, method="json_mode")
        result: IntentResult = await structured_llm.ainvoke([
            SystemMessage(content=_SYSTEM_PROMPT),
            HumanMessage(content=user_message),
        ])
        intent = result.intent
    except Exception as e:
        logger.error("意图解析 structured_output 失败: %s", e, exc_info=True)
        try:
            # 降级：原始 LLM 调用 + 手动 JSON 解析
            response = await llm.ainvoke([
                SystemMessage(content=_SYSTEM_PROMPT),
                HumanMessage(content=user_message),
            ])
            content = response.content if isinstance(response.content, str) else str(response.content)
            parsed = parse_llm_json(content)
            intent = parsed.get("intent", "simple")
        except Exception as e:
            logger.error("意图解析 raw 调用失败: %s", e, exc_info=True)
            # 全部失败：默认 general（安全降级，避免错误路由）
            intent = "general"

    logger.info("意图分类: %s → %s", resolved_query[:50], intent)

    # 将用户消息记录到 Redis 历史中（供后续轮次使用）
    if conversation_id:
        try:
            from app.services.session import append_history
            await append_history(conversation_id, "user", user_query)
        except Exception as e:
            logger.warning("记录用户历史失败: %s", e)

    return {
        "intent": intent,
        "history": history,
    }
