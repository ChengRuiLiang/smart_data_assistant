"""API 执行节点 — 通过 httpx 调用匹配的业务 API。

核心职责：
- 简单意图：调用单个外部 API
- 复杂意图：对每个子任务路由结果并行调用多个 API
- 响应格式归一化：将外部 Result<T> 格式转为内部 ApiResponse 格式
- API 响应缓存：基于 Redis 的 TTL 缓存（5 分钟）
- 执行后保存 intent_tracker 到 Redis（供下一轮 context_resolve 使用）

httpx 客户端生命周期：
- 模块级 AsyncClient 复用 TCP 连接（连接池）
- close_client() 由 FastAPI lifespan shutdown 调用
- 不要创建 per-request 的 client

GET/POST 自动选择：
- 外部业务 API（URL 含 /api/market/ 或非 localhost）→ POST
- 内部 stub（localhost）→ GET
"""

import asyncio
import logging

import httpx

from app.agent.state import AgentState

logger = logging.getLogger(__name__)

# 单次 API 调用超时（秒）
API_TIMEOUT = 30

# 模块级 httpx client，复用 TCP 连接池
_client: httpx.AsyncClient | None = None


async def _get_client() -> httpx.AsyncClient:
    """获取或创建模块级 httpx AsyncClient。"""
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(timeout=API_TIMEOUT)
    return _client


async def close_client() -> None:
    """关闭 httpx 客户端，释放连接池资源。由 FastAPI lifespan shutdown 调用。"""
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
        _client = None


def _normalize_response(raw: dict) -> dict:
    """将外部 API 响应统一为内部 ApiResponse 格式。

    支持两种来源：
    1. 内部 stub（已经是 ApiResponse 格式：status/data/visualization/...）
    2. 外部业务 API（Result<T> 格式：code/message/data/total/fieldDesc）

    归一化后的格式：
    {
        "status": "success" | "error",
        "data": {"records": [...], "fields": [...], "summary": {...}},
        "visualization": {...},
        "llm_hint": "",
        "followups": []
    }
    """
    # 已经是内部格式（stub 返回）
    if "status" in raw and "data" in raw and "code" not in raw:
        return raw

    # Result<T> 格式（外部业务 API 返回）
    code = raw.get("code", 500)
    if code != 200:
        return {
            "status": "error",
            "message": raw.get("message", f"外部API返回错误码 {code}"),
            "data": {},
        }

    raw_data = raw.get("data", [])
    field_desc = raw.get("fieldDesc", {})
    total = raw.get("total", 0)

    # 从 fieldDesc 和样本数据推断字段元信息
    fields = []
    if field_desc and isinstance(raw_data, list) and raw_data:
        sample = raw_data[0] if raw_data else {}
        for key in sample:
            fields.append({
                "name": key,
                "label": field_desc.get(key, key),
                "type": _infer_type(sample[key]),
            })

    return {
        "status": "success",
        "data": {
            "records": raw_data if isinstance(raw_data, list) else [raw_data] if raw_data else [],
            "fields": fields,
            "summary": {"total_records": total},
        },
        "visualization": {},
        "llm_hint": "",
        "followups": [],
    }


def _infer_type(value) -> str:
    """从值推断字段类型，用于前端渲染和 LLM 解读。"""
    if value is None:
        return "string"
    if isinstance(value, bool):
        return "string"  # 布尔值在业务数据中通常显示为是/否
    if isinstance(value, int):
        return "number"
    if isinstance(value, float):
        return "number"
    return "string"


def _should_use_post(url: str) -> bool:
    """判断是否使用 POST 请求。

    外部业务 API 使用 POST（接收 JSON body），内部 stub 使用 GET（query params）。
    """
    return "/api/market/" in url or not url.startswith("http://localhost")


async def _call_single_api(
    endpoint: str,
    params: dict,
    api_id: str = "",
) -> dict:
    """调用单个外部业务 API，自动选择 GET 或 POST。

    Args:
        endpoint: API 地址（完整 URL 或相对路径）
        params: 请求参数（GET 时作为 query params，POST 时作为 JSON body）
        api_id: API 标识，用于日志和缓存

    Returns:
        归一化后的 API 响应
    """
    if not endpoint:
        return {"status": "error", "message": f"API {api_id} 无endpoint配置", "data": {}}

    # 相对路径自动补全为 localhost
    url = endpoint if endpoint.startswith("http") else f"http://localhost:8000{endpoint}"
    use_post = _should_use_post(url)

    try:
        client = await _get_client()
        if use_post:
            logger.info("API %s POST %s body=%s", api_id, url, params)
            response = await client.post(url, json=params)
        else:
            logger.info("API %s GET %s params=%s", api_id, url, params)
            response = await client.get(url, params=params)
        response.raise_for_status()
        raw = response.json()
        return _normalize_response(raw)
    except httpx.TimeoutException:
        logger.error("API %s 调用超时: %s", api_id, url)
        return {"status": "error", "message": f"API调用超时: {api_id}", "data": {}}
    except httpx.HTTPStatusError as e:
        logger.error("API %s 返回错误: %s %s", api_id, e.response.status_code, url)
        return {"status": "error", "message": f"API返回错误 {e.response.status_code}: {api_id}", "data": {}}
    except Exception as e:
        logger.error("API %s 调用失败: %s", api_id, e)
        return {"status": "error", "message": f"API调用失败: {api_id} - {e}", "data": {}}


async def execute_node(state: AgentState) -> dict:
    """调用匹配的业务 API。

    简单意图：调用单个 API（优先读取缓存）。
    复杂意图：对每个子任务路由结果并行调用。

    执行完成后：
    - 保存 last_context 到 Redis（跨轮参数继承）
    - 保存 intent_tracker 到 Redis（state=executed，供下一轮 context_resolve 使用）

    Returns:
        api_responses: API 响应列表（已归一化）
    """
    endpoint = state.get("matched_api_endpoint", "")
    params = state.get("api_params", {})
    sub_task_routes = state.get("sub_task_routes", [])

    # ── 复杂意图：并行调用多个 API ──
    if sub_task_routes:
        return await _execute_sub_tasks(state, sub_task_routes)

    # ── 简单意图：调用单个 API ──
    matched_api = state.get("matched_api", "")
    if not endpoint or not matched_api:
        logger.warning("无匹配的API，跳过执行")
        return {
            "api_responses": [],
            "errors": ["无匹配的API可执行"],
        }

    logger.info("执行API: %s, endpoint=%s, params=%s", matched_api, endpoint, params)

    # 尝试读取缓存（命中则跳过实际调用）
    response = None
    try:
        from app.services.cache import get_cached, set_cached
        cached = await get_cached(matched_api, params)
        if cached:
            logger.info("API %s 命中缓存", matched_api)
            response = cached
    except Exception:
        pass

    # 缓存未命中 → 实际调用
    if response is None:
        response = await _call_single_api(endpoint, params, matched_api)
        # 成功时写入缓存
        if response.get("status") != "error":
            try:
                from app.services.cache import set_cached
                await set_cached(matched_api, params, response)
            except Exception:
                pass

    # 保存当前轮 API 上下文到 Redis，供下一轮跨轮继承
    conversation_id = state.get("conversation_id", "")
    if conversation_id:
        try:
            from app.services.session import save_last_context, save_intent_tracker
            await save_last_context(
                conversation_id,
                matched_api=matched_api,
                api_params=params,
                endpoint=endpoint,
            )
            # 保存 intent_tracker，state 设为 "executed"
            await save_intent_tracker(conversation_id, {
                "current_intent": state.get("intent", "simple"),
                "matched_api": matched_api,
                "api_params": params,
                "state": "executed",
                "original_query": state.get("user_query", ""),
                "category_hint": state.get("category_hint", ""),
                "resolved_query": state.get("resolved_query", ""),
            })
        except Exception:
            pass

    return {
        "api_responses": [response],
    }


async def _execute_sub_tasks(state: AgentState, sub_task_routes: list[dict]) -> dict:
    """对每个子任务路由结果分别调用 API，无依赖的并行执行。

    低置信度或无匹配的子任务跳过执行，生成占位响应。
    """
    # 批量加载 endpoint（减少 DB 查询次数）
    api_endpoints = await _load_endpoints_batch(sub_task_routes)

    tasks = []
    for route_info in sub_task_routes:
        api_id = route_info.get("matched_api", "")
        confidence = route_info.get("confidence", "low")
        if not api_id or confidence == "low":
            tasks.append(_make_placeholder_response(api_id, "低置信度或无匹配"))
            continue

        endpoint = api_endpoints.get(api_id, route_info.get("endpoint", ""))
        params = route_info.get("api_params", state.get("api_params", {}))
        tasks.append(_call_single_api(endpoint, params, api_id))

    # 并行执行所有 API 调用
    responses = await asyncio.gather(*tasks, return_exceptions=True)

    results = []
    for resp in responses:
        if isinstance(resp, Exception):
            logger.error("子任务执行异常: %s", resp)
            results.append({"status": "error", "message": str(resp), "data": {}})
        else:
            results.append(resp)

    logger.info("复杂意图执行完成，%d/%d 成功",
                sum(1 for r in results if r.get("status") != "error"),
                len(results))

    return {
        "api_responses": results,
    }


async def _make_placeholder_response(api_id: str, reason: str) -> dict:
    """为跳过的子任务生成占位响应（低置信度或无匹配时）。"""
    return {"status": "skipped", "message": f"API {api_id}: {reason}", "data": {}}


async def _load_endpoints_batch(sub_task_routes: list[dict]) -> dict[str, str]:
    """从数据库批量加载 API 的 endpoint，减少 DB 查询次数。"""
    api_ids = [r.get("matched_api", "") for r in sub_task_routes if r.get("matched_api")]
    if not api_ids:
        return {}

    try:
        import app.infra.database as db_mod
        from app.models.api_registry import ApiRegistry
        from sqlalchemy import select

        db_mod._ensure_engine()
        async with db_mod.async_session_factory() as db:
            result = await db.execute(
                select(ApiRegistry.id, ApiRegistry.endpoint)
                .where(ApiRegistry.id.in_(api_ids))
            )
            return {row[0]: row[1] for row in result.all()}
    except Exception as e:
        logger.warning("批量加载endpoint失败: %s", e)
        return {}
