"""追问节点 — slot_fill 后发现必填参数缺失时，追问用户补充。

追问机制：
- 使用 Redis clarify_count:{conversation_id} 记录追问轮次
- 最多追问 MAX_CLARIFY_ROUNDS（3）轮
- 超过上限后用已有参数继续执行（降级策略，避免无限追问）
- 每次追问返回 clarification_question 作为 answer 展示给用户

追问流程：
1. slot_fill 检测到缺失必填参数 → needs_clarification=True → 进入 clarify 节点
2. clarify 检查追问轮次，未超限 → 返回追问问题 → END（等用户回复）
3. 用户回复后，新一轮 context_resolve 判断为 param_refinement → 短路到 slot_fill
4. slot_fill 再次检查参数完整性 → 完整则执行，仍缺失则再次追问
5. 追问超过 3 轮 → 强制用已有参数执行
"""

import logging

from app.agent.state import AgentState
from app.infra.redis import get_redis

logger = logging.getLogger(__name__)

# 最大追问轮次，超过后用已有参数继续执行
MAX_CLARIFY_ROUNDS = 3
CLARIFY_COUNT_TTL = 1800  # 追问计数过期时间（30 分钟）


async def _get_clarify_count(conversation_id: str) -> int:
    """从 Redis 读取当前会话的追问轮次。"""
    r = get_redis()
    val = await r.get(f"clarify_count:{conversation_id}")
    return int(val) if val else 0


async def _increment_clarify_count(conversation_id: str) -> int:
    """递增追问轮次并刷新过期时间。"""
    r = get_redis()
    key = f"clarify_count:{conversation_id}"
    count = await r.incr(key)
    await r.expire(key, CLARIFY_COUNT_TTL)
    return count


async def _reset_clarify_count(conversation_id: str) -> None:
    """重置追问计数（追问超限后调用）。"""
    r = get_redis()
    await r.delete(f"clarify_count:{conversation_id}")


async def clarify_node(state: AgentState) -> dict:
    """追问节点：slot_fill 后必填参数缺失时向用户追问。

    处理流程：
    1. 无 conversation_id → 直接返回追问问题（无状态管理）
    2. 从 Redis 读取当前追问轮次
    3. 超过 MAX_CLARIFY_ROUNDS → 重置计数，用已有参数继续执行（needs_clarification=False）
    4. 未超限 → 递增计数，返回追问问题（needs_clarification=True → END 等用户回复）

    Returns:
        answer: 追问问题文本
        needs_clarification: 是否仍需追问（True → END，False → execute）
    """
    conversation_id = state.get("conversation_id", "")
    clarification_question = state.get("clarification_question", "")

    # 无会话 ID → 直接追问，不做轮次管理
    if not conversation_id:
        return {
            "answer": clarification_question or "请问您想查询什么信息？",
            "needs_clarification": True,
        }

    # 从 Redis 读取追问轮次
    try:
        count = await _get_clarify_count(conversation_id)
    except Exception as e:
        logger.warning("读取追问轮次失败: %s", e)
        count = 0

    # 超过上限 → 用已有参数继续执行
    if count >= MAX_CLARIFY_ROUNDS:
        logger.info("会话 %s 追问超过 %d 轮，用已有参数继续查询", conversation_id, MAX_CLARIFY_ROUNDS)
        await _reset_clarify_count(conversation_id)
        return {
            "needs_clarification": False,
        }

    # 递增追问轮次
    try:
        await _increment_clarify_count(conversation_id)
    except Exception as e:
        logger.warning("递增追问轮次失败: %s", e)

    question = clarification_question or "请问您想查询什么信息？"

    return {
        "answer": question,
        "needs_clarification": True,
    }
