"""降级节点 — 路由低置信度或匹配失败时的友好降级回复。

当 RAG 路由的置信度为 low（score < 0.3）时进入此节点。
生成固定的道歉提示，同时将此次查询记录为 bad_case 到 MySQL，
供后续分析优化 RAG 检索和 API 注册覆盖度。
"""

import logging

from app.agent.state import AgentState
from app.services.bad_case import record_bad_case

logger = logging.getLogger(__name__)


async def degrade_node(state: AgentState) -> dict:
    """生成降级回复并记录 bad_case。

    处理流程：
    1. 从 state 获取路由信息（confidence、matched_api、rag_score）
    2. 记录 bad_case 到 MySQL（用于后续分析优化）
    3. 返回固定的道歉提示

    Returns:
        answer: 降级回复文本
        followups: 空列表
        errors: 降级原因
    """
    confidence = state.get("route_confidence", "low")
    user_query = state.get("user_query", "")
    conversation_id = state.get("conversation_id", "")
    matched_api = state.get("matched_api", "")
    rag_score = state.get("rag_score", 0.0)

    logger.info("降级处理: query=%r, confidence=%s", user_query[:50], confidence)

    # 记录 bad case（供后续分析 RAG 覆盖率和 API 注册完善度）
    await record_bad_case(
        user_query=user_query,
        conversation_id=conversation_id or None,
        route_layer="rag",
        matched_api=matched_api or None,
        rag_score=rag_score,
        failure_reason=f"low_confidence:{confidence}",
    )

    return {
        "answer": "抱歉，暂时无法理解您的问题，请尝试换一种方式描述，或联系管理员添加相关API。",
        "followups": [],
        "errors": [f"路由降级: confidence={confidence}"],
    }
