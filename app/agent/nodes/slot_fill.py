"""槽位填充节点 — 根据 API 的 input_schema 动态提取调用参数。

核心设计：先路由再提取参数。槽位提取不是基于固定的字段列表，
而是根据 RAG 匹配到的 API 的 input_schema（JSON Schema）动态决定。
这样不同 API 可以有完全不同的入参结构。

参数提取流程：
1. 从 MySQL 加载匹配 API 的 input_schema 和 endpoint
2. 用主模型根据 schema 定义从用户查询中提取参数
3. 对 param_refinement/correction 场景，使用 _merge_params 合并新旧参数
4. 检查必填参数是否完整，缺失时生成追问

复杂意图支持：
- 批量加载所有子任务 API 的 schema
- asyncio.gather 并行提取参数
- 每个子任务独立检查必填参数

兼容性处理：
- SlotFillResult 使用 ConfigDict(extra="allow")，因为 Qwen 模型倾向将参数平铺到顶层
- 提取代码同时处理嵌套（params: {...}）和平铺两种格式
"""

import asyncio
import logging
from datetime import date

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, ConfigDict

from app.agent.nodes.utils import parse_llm_json
from app.agent.state import AgentState
from app.infra.llm import get_llm
from app.services.session import get_history

logger = logging.getLogger(__name__)


class SlotFillResult(BaseModel):
    """动态槽位填充结果。

    使用 ConfigDict(extra="allow") 允许 LLM 将提取的参数平铺到顶层。
    Qwen 等模型常见行为：不嵌套在 params 下，而是直接放在顶层。
    """

    model_config = ConfigDict(extra="allow")

    missing_required: list[str] = []          # 缺失的必填参数名列表
    clarification_question: str = ""          # 追问话术


# ── 系统提示词 ─────────────────────────────────────────────────────────────────
# 注意：Dashscope/Qwen 的 json_mode 要求 prompt 中包含 "json" 关键词

_SYSTEM_PROMPT = """\
你是一个参数提取模块。根据API的输入参数定义，从用户问题中提取参数值。

## 规则

1. 严格只提取API定义中存在的参数
2. 用户问题中没有提到的参数，设为 null
3. 时间相关：用户说"本月"→ 转换为具体日期范围，如 "2026-04-01" 到 "2026-04-30"
4. 数量相关：用户说"前10"→ 提取为数字 10
5. 如果缺少必填参数（required中列出的），在missing_required中列出参数名，并在clarification_question中生成一个简短的追问

## 有合理默认值时不要追问

- 时间的默认值：本月
- 排序的默认值：降序
- top_n的默认值：1000

请以 json 格式返回。"""


# ── Helpers ────────────────────────────────────────────────────────────────────


def _build_extraction_prompt(
    user_query: str,
    input_schema: dict,
    history: list[dict],
) -> str:
    """构建参数提取的提示词，包含 API 的 schema 定义和历史对话。

    将 input_schema 中的 properties 转换为自然语言描述，
    标注必填字段和默认值，帮助 LLM 准确提取参数。
    """
    properties = input_schema.get("properties", {})
    required = input_schema.get("required", [])

    # 将 JSON Schema 转换为 LLM 友好的自然语言描述
    schema_desc = "API输入参数定义:\n"
    for name, prop in properties.items():
        ptype = prop.get("type", "string")
        desc = prop.get("description", "")
        default = prop.get("default")
        is_required = " (必填)" if name in required else ""
        default_note = f", 默认值: {default}" if default is not None else ""
        desc_note = f", 说明: {desc}" if desc else ""
        schema_desc += f"  - {name}: 类型={ptype}{is_required}{default_note}{desc_note}\n"

    if required:
        schema_desc += f"\n必填参数: {', '.join(required)}\n"

    parts = [schema_desc]

    # 拼接历史对话，帮助理解跨轮参数继承
    if history:
        parts.append("\n【历史对话】")
        for msg in reversed(history[:6]):
            role = "用户" if msg.get("role") == "user" else "助手"
            parts.append(f"{role}: {msg.get('content', '')[:200]}")
        parts.append("")

    parts.append(f"【用户问题】\n{user_query}")

    return "\n".join(parts)


async def _load_api_schema(api_id: str) -> dict:
    """从 MySQL 加载单个 API 的 input_schema 和 endpoint。"""
    if not api_id:
        return {}
    try:
        from app.infra.database import DbSession
        from app.models.api_registry import ApiRegistry
        from sqlalchemy import select

        async with DbSession() as db:
            result = await db.execute(
                select(ApiRegistry.input_schema, ApiRegistry.endpoint)
                .where(ApiRegistry.id == api_id)
            )
            row = result.first()
            if row:
                return {"input_schema": row[0], "endpoint": row[1]}
    except Exception as e:
        logger.warning("加载API schema失败: %s", e)
    return {}


async def _load_api_schemas_batch(api_ids: list[str]) -> dict[str, dict]:
    """批量加载多个 API 的 input_schema 和 endpoint，减少 DB 查询次数。"""
    if not api_ids:
        return {}
    try:
        from app.infra.database import DbSession
        from app.models.api_registry import ApiRegistry
        from sqlalchemy import select

        async with DbSession() as db:
            result = await db.execute(
                select(ApiRegistry.id, ApiRegistry.input_schema, ApiRegistry.endpoint)
                .where(ApiRegistry.id.in_(api_ids))
            )
            return {row[0]: {"input_schema": row[1], "endpoint": row[2]} for row in result.all()}
    except Exception as e:
        logger.warning("批量加载API schema失败: %s", e)
        return {}


def _merge_params(new_params: dict, prev_params: dict, input_schema: dict) -> dict:
    """合并新提取的参数与上一轮参数。

    合并策略：
    - 新参数覆盖旧参数（用户显式修改的）
    - 未提到的参数从 prev_params 继承
    - 只保留 input_schema.properties 中定义的参数（过滤掉无效字段）

    例：prev={region:"华东", year:"2026"}, new={region:"西南"} → {region:"西南", year:"2026"}
    """
    if not prev_params:
        return new_params
    schema_props = set(input_schema.get("properties", {}).keys())
    merged = dict(prev_params)
    for key, value in new_params.items():
        if key in schema_props and value is not None:
            merged[key] = value
    return {k: v for k, v in merged.items() if k in schema_props}


async def _extract_params_for_api(
    user_query: str,
    input_schema: dict,
    history: list[dict],
) -> tuple[dict, list[str], str]:
    """对单个 API 做参数提取。

    使用主模型根据 input_schema 从用户查询中提取参数。
    优先使用 structured_output，失败时降级为手动 JSON 解析。

    Returns:
        (params, missing_required, clarification_question)
    """
    extraction_prompt = _build_extraction_prompt(user_query, input_schema, history)
    # 注入当前日期，帮助 LLM 解析"本月"、"上个月"等相对时间
    date_context = f"\n当前日期: {date.today().isoformat()}\n"
    extraction_prompt = date_context + extraction_prompt

    llm = get_llm()

    try:
        # 优先使用结构化输出
        structured_llm = llm.with_structured_output(SlotFillResult, method="json_mode")
        result: SlotFillResult = await structured_llm.ainvoke([
            SystemMessage(content=_SYSTEM_PROMPT),
            HumanMessage(content=extraction_prompt),
        ])
        raw = result.model_dump()
        # LLM 可能将参数平铺到顶层或嵌套在 params 下，统一提取
        known = {"missing_required", "clarification_question", "params"}
        if "params" in raw and isinstance(raw["params"], dict):
            params = {k: v for k, v in raw["params"].items() if v is not None}
        else:
            params = {k: v for k, v in raw.items() if k not in known and v is not None}
        return params, result.missing_required, result.clarification_question
    except Exception as e:
        logger.info(f"提取请求参数错误：{e}")
        try:
            # 降级：原始调用 + 手动 JSON 解析
            response = await llm.ainvoke([
                SystemMessage(content=_SYSTEM_PROMPT),
                HumanMessage(content=extraction_prompt),
            ])
            content = response.content if isinstance(response.content, str) else str(response.content)
            parsed = parse_llm_json(content)
            known = {"missing_required", "clarification_question", "params"}
            if "params" in parsed and isinstance(parsed["params"], dict):
                params = {k: v for k, v in parsed["params"].items() if v is not None}
            else:
                params = {k: v for k, v in parsed.items() if k not in known and v is not None}
            return params, parsed.get("missing_required", []), parsed.get("clarification_question", "")
        except Exception as e:
            logger.error("参数提取失败: %s", e)
            return {}, [], ""


# ── Node ───────────────────────────────────────────────────────────────────────


async def slot_fill_node(state: AgentState) -> dict:
    """根据匹配到的 API 的 input_schema 动态提取调用参数。

    支持两种场景：
    - 简单意图：提取单个 API 的参数
    - 复杂意图：遍历 sub_task_routes，对每个子任务的 API 并行提取参数

    跨轮参数继承：
    - 从 Redis 加载上一轮 API 调用上下文
    - 将上一轮参数追加到 history 中（帮助 LLM 理解"换成XXX"等指代）
    - 使用 _merge_params 合并新旧参数

    Returns:
        matched_api_endpoint: API 调用地址
        matched_api_schema: input_schema（简单意图时）
        api_params: 提取的参数
        needs_clarification: 是否缺失必填参数
        clarification_question: 追问话术
        sub_task_routes: 更新后的路由列表（复杂意图时）
    """
    user_query = state.get("user_query", "")
    matched_api = state.get("matched_api", "")
    sub_task_routes = state.get("sub_task_routes", [])
    conversation_id = state.get("conversation_id", "")
    history = state.get("history", [])

    # 加载上一轮 API 调用上下文（用于跨轮参数继承）
    prev_ctx = {}
    if conversation_id:
        try:
            from app.services.session import get_last_context
            prev_ctx = await get_last_context(conversation_id)
        except Exception:
            pass

    # 将上一轮上下文追加到 history 中，帮助 LLM 理解 "换成上月" 等指代
    if prev_ctx and prev_ctx.get("api_params"):
        prev_desc = f"上一轮查询: API={prev_ctx.get('matched_api','')}, 参数={prev_ctx.get('api_params',{})}"
        history = [*history, {"role": "system", "content": prev_desc}]

    # ── 复杂意图：并行提取每个子任务的参数 ──
    if sub_task_routes:
        return await _slot_fill_multi(user_query, sub_task_routes, history)

    # ── 简单意图：提取单个 API 参数 ──
    return await _slot_fill_single(state, user_query, matched_api, history)


async def _slot_fill_single(
    state: AgentState,
    user_query: str,
    matched_api: str,
    history: list[dict],
) -> dict:
    """简单意图的单 API 参数提取。"""
    # 从 MySQL 加载 API 的 input_schema 和 endpoint
    api_info = await _load_api_schema(matched_api)
    input_schema = api_info.get("input_schema", {})
    endpoint = api_info.get("endpoint", "")

    # 无 schema（API 未注册或配置缺失）→ 跳过提取
    if not input_schema:
        return {
            "matched_api_endpoint": endpoint,
            "matched_api_schema": input_schema,
            "api_params": {},
            "needs_clarification": False,
            "clarification_question": "",
        }

    # 使用改写后的查询（如有）进行参数提取，指代消解后更准确
    extraction_query = state.get("resolved_query") or user_query
    params, missing, question = await _extract_params_for_api(extraction_query, input_schema, history)

    # 与上一轮参数合并（处理 param_refinement 场景）
    prev_params = state.get("prev_api_params", {})
    if prev_params:
        params = _merge_params(params, prev_params, input_schema)

    needs_clarification = bool(missing and question)

    logger.info("API %s 参数提取: %s, 缺失: %s", matched_api, params, missing)

    # 追问时保存 tracker 状态为 awaiting_params，供下一轮 context_resolve 判断
    conversation_id = state.get("conversation_id", "")
    if needs_clarification and conversation_id:
        try:
            from app.services.session import save_intent_tracker
            await save_intent_tracker(conversation_id, {
                "current_intent": state.get("intent", "simple"),
                "matched_api": matched_api,
                "api_params": params,
                "state": "awaiting_params",
                "original_query": user_query,
                "category_hint": state.get("category_hint", ""),
                "resolved_query": state.get("resolved_query", ""),
            })
        except Exception:
            pass

    return {
        "matched_api_endpoint": endpoint,
        "matched_api_schema": input_schema,
        "api_params": params,
        "needs_clarification": needs_clarification,
        "clarification_question": question,
    }


async def _slot_fill_multi(
    user_query: str,
    sub_task_routes: list[dict],
    history: list[dict],
) -> dict:
    """复杂意图的多 API 参数提取。

    批量加载所有 API 的 schema，然后并行提取参数。
    只要有任意子任务缺失必填参数，就触发追问。
    """
    # 批量加载所有 API 的 schema（减少 DB 查询次数）
    api_ids = [r.get("matched_api", "") for r in sub_task_routes if r.get("matched_api")]
    api_infos = await _load_api_schemas_batch(api_ids)

    all_missing: list[str] = []
    all_question_parts: list[str] = []

    # 并行提取所有子任务的参数
    async def _extract_for_route(route_info: dict) -> tuple[dict, list[str], str]:
        api_id = route_info.get("matched_api", "")
        task_query = route_info.get("query", user_query)
        if not api_id:
            return {}, [], ""
        info = api_infos.get(api_id, {})
        input_schema = info.get("input_schema", {})
        endpoint = info.get("endpoint", "")
        route_info["endpoint"] = endpoint  # 写回 endpoint 供 execute 使用
        if not input_schema:
            return {}, [], ""
        return await _extract_params_for_api(task_query, input_schema, history)

    results = await asyncio.gather(
        *[_extract_for_route(r) for r in sub_task_routes],
        return_exceptions=True,
    )

    # 收集提取结果，写回 sub_task_routes
    for route_info, result in zip(sub_task_routes, results):
        if isinstance(result, Exception):
            logger.error("子任务 %s 参数提取异常: %s", route_info.get("sub_task_idx"), result)
            route_info["api_params"] = {}
            continue
        params, missing, question = result
        route_info["api_params"] = params
        if missing:
            all_missing.extend(missing)
            if question:
                all_question_parts.append(question)
        logger.info("子任务 %s API %s 参数: %s, 缺失: %s",
                    route_info.get("sub_task_idx"), route_info.get("matched_api"), params, missing)

    # 只要有任意子任务缺失必填参数，就需要追问
    needs_clarification = bool(all_missing)
    clarification = " ".join(all_question_parts) if all_question_parts else ""

    # 用第一个有效 API 的 endpoint 作为主 endpoint
    first_endpoint = ""
    for r in sub_task_routes:
        if r.get("endpoint"):
            first_endpoint = r["endpoint"]
            break

    return {
        "matched_api_endpoint": first_endpoint,
        "matched_api_schema": {},
        "api_params": sub_task_routes[0].get("api_params", {}) if sub_task_routes else {},
        "needs_clarification": needs_clarification,
        "clarification_question": clarification,
        "sub_task_routes": sub_task_routes,  # 更新后的路由（含 api_params 和 endpoint）
    }
