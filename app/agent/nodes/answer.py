"""回答生成节点 — 基于单个 API 响应生成自然语言回答。

从 execute 节点获取的 API 响应中提取数据，构建 prompt 让主模型生成
简洁、准确的中文回答。

回答生成策略：
1. 使用 API 响应中的 records、fields、summary、narrative、llm_hint 构建 prompt
2. 主模型生成 3-5 句话的自然语言回答
3. API 返回错误时记录 bad_case 并告知用户
4. LLM 调用失败时降级为 narrative 摘要或原始记录数

同时输出结构化数据（records + fields + visualization）供前端渲染图表和表格。
"""

import logging

from langchain_core.messages import HumanMessage, SystemMessage

from app.agent.state import AgentState
from app.infra.llm import get_llm

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
你是数据查询助手。根据API返回的数据，用简洁的中文回答用户的问题。

## 回答规则

1. 直接陈述关键数据，不要说"根据查询结果"
2. 如果有summary.highlights，直接引用其中的关键发现
3. 如果有visualization.narrative，直接引用
4. 数值带单位（元、件、%等），大数字用万/亿表示
5. 如果数据为空，告诉用户"未查询到相关数据"
6. 回答控制在3-5句话以内"""


def _build_answer_prompt(user_query: str, api_response: dict) -> str:
    """构建发给 LLM 的回答生成提示。

    将 API 响应中的各维度数据格式化为 LLM 可读的文本：
    - records：实际数据记录（截取前 20 条，避免超出 LLM 上下文）
    - fields：字段说明（中文名、类型）
    - summary：数据摘要统计
    - llm_hint：数据解读提示
    - narrative：预生成的一句话叙述
    """
    import json

    parts = [f"用户问题: {user_query}\n"]

    # API 返回的数据
    data = api_response.get("data", {})
    if data:
        records = data.get("records", [])
        fields = data.get("fields", [])
        summary = data.get("summary", {})

        if records:
            # 控制数据量，避免超出 LLM 上下文
            sample = records[:20]
            parts.append(f"数据记录({len(records)}条，展示前{len(sample)}条):")
            parts.append(json.dumps(sample, ensure_ascii=False, indent=2))

        if fields:
            field_desc = [f"{f.get('name','')}(中文名:{f.get('label','')}, 类型:{f.get('type','')})" for f in fields]
            parts.append(f"字段说明: {', '.join(field_desc)}")

        if summary:
            parts.append(f"数据摘要: {json.dumps(summary, ensure_ascii=False)}")

    # LLM 解读提示（来自 API 注册时的配置）
    llm_hint = api_response.get("llm_hint", "")
    if llm_hint:
        parts.append(f"\n注意: {llm_hint}")

    # 预生成的数据叙述
    viz = api_response.get("visualization", {})
    narrative = viz.get("narrative", "")
    if narrative:
        parts.append(f"数据叙述: {narrative}")

    return "\n".join(parts)


async def answer_node(state: AgentState) -> dict:
    """基于单个 API 响应生成自然语言回答。

    处理流程：
    1. 获取 api_responses 中的第一个响应
    2. API 返回错误 → 记录 bad_case + 返回错误提示
    3. 构建 prompt，调用主模型生成回答
    4. LLM 失败时降级为 narrative 或原始统计
    5. 提取结构化数据和推荐追问

    Returns:
        answer: LLM 生成的自然语言回答
        structured_data: 结构化数据（records + fields + visualization）
        followups: 推荐的追问列表
    """
    user_query = state.get("user_query", "")
    api_responses = state.get("api_responses", [])

    # 无 API 响应 → 通用错误提示
    if not api_responses:
        return {
            "answer": "未获取到数据，请稍后重试或换个方式描述您的问题。",
            "structured_data": {},
            "followups": [],
        }

    api_response = api_responses[0]

    # API 返回错误 → 记录 bad_case + 返回错误提示
    status = api_response.get("status", "success")
    if status == "error":
        error_msg = api_response.get("message", "数据查询失败")
        conversation_id = state.get("conversation_id", "")
        matched_api = state.get("matched_api", "")
        try:
            from app.services.bad_case import record_bad_case
            await record_bad_case(
                user_query=user_query,
                conversation_id=conversation_id or None,
                route_layer="execute",
                matched_api=matched_api or None,
                failure_reason=f"api_error: {error_msg}",
            )
        except Exception:
            pass
        return {
            "answer": f"数据查询失败: {error_msg}。请稍后重试。",
            "structured_data": {},
            "followups": [],
            "errors": [error_msg],
        }

    # 构建 prompt 并调用 LLM 生成回答
    answer_prompt = _build_answer_prompt(user_query, api_response)
    llm = get_llm()

    try:
        response = await llm.ainvoke([
            SystemMessage(content=_SYSTEM_PROMPT),
            HumanMessage(content=answer_prompt),
        ])
        answer = response.content if isinstance(response.content, str) else str(response.content)
    except Exception as e:
        logger.error("回答生成失败: %s", e)
        # 降级：直接用预生成的叙述或原始记录数
        narrative = api_response.get("visualization", {}).get("narrative", "")
        answer = narrative or f"数据查询完成，共 {len(api_response.get('data', {}).get('records', []))} 条记录。"

    # 提取结构化数据供前端渲染
    structured_data = {
        "records": api_response.get("data", {}).get("records", []),
        "fields": api_response.get("data", {}).get("fields", []),
        "visualization": api_response.get("visualization", {}),
    }

    followups = api_response.get("followups", [])

    return {
        "answer": answer,
        "structured_data": structured_data,
        "followups": followups,
    }
