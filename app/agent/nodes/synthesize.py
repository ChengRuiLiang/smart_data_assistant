"""结果合成节点 — 合并多个 API 响应为统一回答。

当复杂意图（complex）的多个子任务 API 都执行完毕后进入此节点。
将所有子任务的 API 响应汇总，构建合并 prompt，让主模型生成综合分析。

合成策略：
1. 分别总结每个子任务的关键发现
2. 指出多个维度之间的关联（如"销售额最高的产品库存偏低"）
3. 对失败的子任务告知用户部分数据获取失败
4. 合并所有 records、fields、visualization 供前端渲染
"""

import json
import logging

from langchain_core.messages import HumanMessage, SystemMessage

from app.agent.state import AgentState
from app.infra.llm import get_llm

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
你是数据查询助手。用户提出了一个涉及多个数据维度的复杂问题，你需要将多个API的结果合并为一段完整的回答。

## 回答规则

1. 分别总结每个API的关键发现，然后用一段话整合
2. 如果多个数据之间有关联，指出关联（如"销售额最高的产品库存偏低"）
3. 数值带单位，大数字用万/亿
4. 回答控制在5-8句话
5. 如果某个API返回了错误，告知用户部分数据获取失败，展示成功的数据"""


async def synthesize_node(state: AgentState) -> dict:
    """合并多个子任务的 API 响应，调用主模型生成统一回答。

    处理流程：
    1. 遍历所有 api_responses，按子任务构建数据描述
    2. 对每个子任务展示：记录数、样本数据、摘要、提示、叙述
    3. 跳过 error/skipped 状态的子任务（标注失败原因）
    4. 调用主模型生成 5-8 句话的综合分析
    5. 合并所有 records、fields、visualization 和 followups

    Returns:
        answer: LLM 生成的综合分析
        structured_data: 合并后的结构化数据
        followups: 合并后的推荐追问（最多 5 条）
    """
    user_query = state.get("user_query", "")
    api_responses = state.get("api_responses", [])
    sub_tasks = state.get("sub_tasks", [])

    if not api_responses:
        return {
            "answer": "数据查询完成，但未获取到有效结果。",
            "structured_data": {},
            "followups": [],
        }

    # 构建多结果合并提示
    parts = [f"用户问题: {user_query}\n"]
    parts.append(f"共 {len(api_responses)} 个子查询结果:\n")

    all_records: list[dict] = []
    all_fields: list[dict] = []
    all_followups: list[str] = []
    all_visualizations: list[dict] = []

    for i, resp in enumerate(api_responses):
        # 子任务描述（来自 decompose 的 query 字段）
        task_desc = sub_tasks[i].get("query", f"子查询{i+1}") if i < len(sub_tasks) else f"子查询{i+1}"
        parts.append(f"--- 子查询{i+1}: {task_desc} ---")

        status = resp.get("status", "success")
        if status == "error" or status == "skipped":
            parts.append(f"状态: {resp.get('message', '获取失败')}\n")
            continue

        data = resp.get("data", {})
        records = data.get("records", [])
        summary = data.get("summary", {})
        fields = data.get("fields", [])

        if records:
            sample = records[:15]  # 控制数据量
            parts.append(f"数据({len(records)}条): {json.dumps(sample, ensure_ascii=False)}")
            all_records.extend(records)
        if fields:
            all_fields.extend(fields)
        if summary:
            parts.append(f"摘要: {json.dumps(summary, ensure_ascii=False)}")

        # API 注册时配置的 LLM 解读提示
        llm_hint = resp.get("llm_hint", "")
        if llm_hint:
            parts.append(f"提示: {llm_hint}")

        # 预生成的数据叙述
        narrative = resp.get("visualization", {}).get("narrative", "")
        if narrative:
            parts.append(f"叙述: {narrative}")

        # 图表配置
        viz = resp.get("visualization", {})
        if viz.get("chart_config"):
            all_visualizations.append(viz)

        followups = resp.get("followups", [])
        all_followups.extend(followups)

        parts.append("")

    # 调用主模型生成综合回答
    llm = get_llm()
    try:
        response = await llm.ainvoke([
            SystemMessage(content=_SYSTEM_PROMPT),
            HumanMessage(content="\n".join(parts)),
        ])
        answer = response.content if isinstance(response.content, str) else str(response.content)
    except Exception as e:
        logger.error("结果合成失败: %s", e)
        answer = "数据查询完成，共获取到多个维度的数据。"

    return {
        "answer": answer,
        "structured_data": {
            "records": all_records,
            "fields": all_fields,
            "visualizations": all_visualizations,
        },
        "followups": all_followups[:5],  # 限制追问数量
    }
