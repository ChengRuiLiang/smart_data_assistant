"""RAG 路由节点 — 通过 Milvus 混合检索匹配最合适的 API。

根据用户查询（优先使用 context_resolve 改写后的 resolved_query），
在 Milvus 中进行 Dense + BM25 混合搜索，找到最匹配的 API。

路由策略：
- 简单意图：单次 RAG 搜索，返回 Top-1 匹配
- 复杂意图：对 decompose 拆出的每个子任务独立搜索

置信度阈值（基于 WeightedRanker 输出的 0~1 分数）：
- ≥0.5 → high：高置信度匹配
- 0.3~0.5 → medium：中等置信度
- <0.3 → low：低置信度，触发降级

输出说明：
- matched_api_endpoint 和 matched_api_schema 设为空，由 slot_fill/execute 节点从 DB 懒加载
- sub_task_routes 列表仅在复杂意图时填充
"""

import logging

from app.agent.state import AgentState
from app.services.retrieval import hybrid_search

logger = logging.getLogger(__name__)

# WeightedRanker 输出 0~1 相似度分，据此映射置信度
_HIGH_THRESHOLD = 0.5
_MEDIUM_THRESHOLD = 0.3


def _map_confidence(score: float) -> str:
    """将 RAG 检索得分映射为置信度等级。"""
    if score >= _HIGH_THRESHOLD:
        return "high"
    if score >= _MEDIUM_THRESHOLD:
        return "medium"
    return "low"


def _enhance_query(query: str, history: list[dict]) -> str:
    """上下文增强：拼接最近历史，帮助理解指代和省略。

    例："换成上月的" + 历史"各产品本月销售额" → "换成上月的 各产品本月销售额"
    这是 context_resolve 改写之前的 fallback 增强，当前优先使用 resolved_query。
    """
    if not history:
        return query

    # 取最近 1-2 轮用户消息作为补充上下文
    context_parts = []
    for msg in history[:3]:
        if msg.get("role") == "user":
            context_parts.append(msg.get("content", "")[:100])

    if not context_parts:
        return query

    return f"{query} {' '.join(context_parts)}".strip()


async def route_node(state: AgentState) -> dict:
    """RAG 路由节点：通过 Milvus 混合检索匹配 API。

    处理流程：
    - 简单意图：优先使用改写后的 resolved_query，fallback 到历史拼接增强
    - 复杂意图：对每个子任务独立搜索
    - 使用 category_hint 做 Milvus 分类过滤（可选）
    - endpoint 和 input_schema 由下游节点从 DB 懒加载

    Returns:
        matched_api: 匹配到的 API ID
        matched_api_endpoint: 空（由 slot_fill 填充）
        matched_api_schema: 空（由 slot_fill 填充）
        rag_score: 检索得分
        route_confidence: 置信度
        sub_task_routes: 复杂意图时的子任务路由列表
    """
    query = state.get("user_query", "")
    history = state.get("history", [])
    sub_tasks = state.get("sub_tasks", [])
    category_hint = state.get("category_hint")

    # ── 复杂意图：对每个子任务独立路由 ──
    if sub_tasks:
        return await _route_sub_tasks(sub_tasks, category_hint)

    # ── 简单意图：单次搜索 ──
    # 优先使用改写后的查询（指代消解更准确），fallback 到历史拼接
    search_query = state.get("resolved_query") or _enhance_query(query, history)
    results = await hybrid_search(search_query, top_k=3, category_filter=category_hint or None)

    if not results:
        return _empty_route()

    best = results[0]
    confidence = _map_confidence(best["score"])

    return {
        "matched_api": best["api_id"],
        "matched_api_endpoint": "",  # 由 slot_fill 从 DB 加载
        "matched_api_schema": {},    # 由 slot_fill 从 DB 加载
        "rag_score": best["score"],
        "route_confidence": confidence,
    }


async def _route_sub_tasks(sub_tasks: list[dict], category_hint: str | None = None) -> dict:
    """复杂意图的多路路由：对每个子任务独立做 RAG 搜索。

    每个子任务生成独立的路由结果（包含 matched_api、score、confidence），
    收集到 sub_task_routes 列表供后续 slot_fill 和 execute 使用。
    """
    routes = []
    any_valid = False

    for i, task in enumerate(sub_tasks):
        task_query = task.get("query", "")
        api_hint = task.get("api_hint", "")
        # 将 api_hint 拼接到查询中，提高 RAG 匹配精度
        full_query = f"{task_query} {api_hint}".strip() if api_hint else task_query

        results = await hybrid_search(full_query, top_k=3, category_filter=category_hint or None)

        if results:
            best = results[0]
            confidence = _map_confidence(best["score"])
            routes.append({
                "sub_task_idx": i,
                "query": task_query,
                "matched_api": best["api_id"],
                "api_name": best["api_name"],
                "score": best["score"],
                "confidence": confidence,
            })
            if confidence != "low":
                any_valid = True
        else:
            routes.append({
                "sub_task_idx": i,
                "query": task_query,
                "matched_api": "",
                "score": 0.0,
                "confidence": "low",
            })

    # 整体置信度：只要有一个非 low 即 medium
    overall_confidence = "medium" if any_valid else "low"

    return {
        "matched_api": routes[0]["matched_api"] if routes else "",
        "matched_api_endpoint": "",
        "matched_api_schema": {},
        "rag_score": routes[0]["score"] if routes else 0.0,
        "route_confidence": overall_confidence,
        "sub_task_routes": routes,
    }


def _empty_route() -> dict:
    """无匹配结果时的空路由返回。"""
    return {
        "matched_api": "",
        "matched_api_endpoint": "",
        "matched_api_schema": {},
        "rag_score": 0.0,
        "route_confidence": "low",
    }
