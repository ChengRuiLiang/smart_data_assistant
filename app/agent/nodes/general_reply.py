"""通用回复节点 — 处理非数据查询的通用对话（闲聊、打招呼、功能询问等）。

当 intent_parse 判定用户消息为 general（非数据查询）时进入此节点。
不调用任何外部 API 或 LLM，直接返回固定的功能介绍回复。

设计意图：
- 快速响应非数据查询，避免不必要的 LLM 调用
- 引导用户使用数据查询功能
"""

from app.agent.state import AgentState


async def general_reply_node(state: AgentState) -> dict:
    """对非数据查询返回固定回复。

    不调用 LLM 或外部 API，直接返回预设的功能介绍。

    Returns:
        answer: 固定的功能介绍文本
    """
    user_query = state.get("user_query", "")

    reply = (
        "我是数据查询助手，可以帮您查询业务数据，比如销售额、库存、客户信息等。\n"
        "请直接描述您想了解的数据，例如「本月各产品销售额」或「库存不足的商品有哪些」。"
    )

    return {
        "answer": reply,
    }
