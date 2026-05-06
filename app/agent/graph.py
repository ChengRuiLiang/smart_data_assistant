"""LangGraph 智能体工作流定义。

构建并编译 LangGraph StateGraph，定义 11 个处理节点和 5 个条件路由函数。
核心流程：上下文分析 → 意图分类 → RAG 路由匹配 API → 动态提取参数 → 追问 → 执行 → 回答。

图结构：
    ENTRY → context_resolve（入口，判断对话类型 + 改写 query）
              ├─ param_refinement / correction → slot_fill（短路，跳过意图分类和路由）
              └─ new_topic / follow_up → intent_parse
                                          ├─ general → general_reply → END
                                          ├─ ambiguous → clarify → END
                                          ├─ complex → decompose → route
                                          └─ simple → route
                                                              ├─ low confidence → degrade → END
                                                              └─ medium+ → slot_fill
                                                                              ├─ 缺失参数 → clarify → END / execute
                                                                              └─ 参数完整 → execute
                                                                                              ├─ 有子任务 → synthesize → END
                                                                                              └─ 单任务 → answer → END

编译后的图实例 agent_graph 供 SSE 端点直接调用 astream()。
"""

from langgraph.graph import END, StateGraph

from app.agent.nodes.answer import answer_node
from app.agent.nodes.clarify import clarify_node
from app.agent.nodes.context_resolve import context_resolve_node
from app.agent.nodes.decompose import decompose_node
from app.agent.nodes.degrade import degrade_node
from app.agent.nodes.execute import execute_node
from app.agent.nodes.general_reply import general_reply_node
from app.agent.nodes.intent_parse import intent_parse_node
from app.agent.nodes.route import route_node
from app.agent.nodes.slot_fill import slot_fill_node
from app.agent.nodes.synthesize import synthesize_node
from app.agent.state import AgentState


# ── 条件路由函数 ─────────────────────────────────────────────────────────────────
# 每个路由函数根据 state 中的字段值决定下一个执行节点。


def _route_after_context_resolve(state: AgentState) -> str:
    """上下文分析后的路由决策。

    param_refinement（参数微调，如"换成西南"）和 correction（修正，如"不是华东"）
    可以直接短路到 slot_fill，复用上一轮的 matched_api，跳过意图分类和 RAG 路由。
    其他类型走正常的 intent_parse 流程。
    """
    turn_type = state.get("turn_type", "new_topic")
    if turn_type in ("param_refinement", "correction"):
        return "slot_fill"
    return "intent_parse"


def _route_after_intent(state: AgentState) -> str:
    """意图解析后的路由决策。

    - general：非数据查询（闲聊），直接固定回复
    - ambiguous：过于模糊，走追问
    - complex：需要多个 API 协同，先拆解
    - simple：单个 API 即可回答，直接路由
    """
    if state.get("intent") == "general":
        return "general_reply"
    if state.get("intent") == "ambiguous":
        return "clarify"
    if state.get("intent") == "complex":
        return "decompose"
    return "route"


def _route_after_route(state: AgentState) -> str:
    """RAG 路由后的决策：低置信度降级，否则进入槽位提取。"""
    confidence = state.get("route_confidence", "low")
    if confidence == "low":
        return "degrade"
    return "slot_fill"


def _route_after_slot_fill(state: AgentState) -> str:
    """槽位填充后的决策：缺失必填参数则追问用户，否则执行 API 调用。"""
    if state.get("needs_clarification"):
        return "clarify"
    return "execute"


def _route_after_clarify(state: AgentState) -> str:
    """追问后的决策：仍需追问则结束（等用户回复），否则直接执行。

    当用户回答了追问但参数仍不完整时，clarify 节点会在追问轮次 ≥ 3 后
    设置 needs_clarification=False，用已有参数继续执行。
    """
    if state.get("needs_clarification"):
        return END
    return "execute"


def _route_after_execute(state: AgentState) -> str:
    """执行后的决策：有子任务（复杂意图）走多结果合成，否则走单结果回答。"""
    if state.get("sub_tasks"):
        return "synthesize"
    return "answer"


# ── 图构建 ───────────────────────────────────────────────────────────────────────


def build_agent_graph() -> StateGraph:
    """构建 LangGraph 状态图，注册所有节点和边。"""
    graph = StateGraph(AgentState)

    # ── 注册 11 个处理节点 ──
    graph.add_node("context_resolve", context_resolve_node)  # 入口：上下文分析 + query 改写
    graph.add_node("intent_parse", intent_parse_node)        # 意图分类
    graph.add_node("decompose", decompose_node)              # 复杂查询拆解
    graph.add_node("route", route_node)                      # RAG 路由匹配
    graph.add_node("degrade", degrade_node)                  # 低置信度降级
    graph.add_node("slot_fill", slot_fill_node)              # 动态槽位提取
    graph.add_node("clarify", clarify_node)                  # 参数追问
    graph.add_node("execute", execute_node)                  # API 调用执行
    graph.add_node("synthesize", synthesize_node)            # 多 API 结果合成
    graph.add_node("answer", answer_node)                    # 单 API 回答生成
    graph.add_node("general_reply", general_reply_node)      # 通用闲聊回复

    # ── 入口 ──
    graph.set_entry_point("context_resolve")

    # ── 条件边（根据路由函数动态选择下一节点） ──
    graph.add_conditional_edges("context_resolve", _route_after_context_resolve)
    graph.add_conditional_edges("intent_parse", _route_after_intent)
    graph.add_conditional_edges("route", _route_after_route)
    graph.add_conditional_edges("slot_fill", _route_after_slot_fill)
    graph.add_conditional_edges("clarify", _route_after_clarify)
    graph.add_conditional_edges("execute", _route_after_execute)

    # ── 固定边（无条件跳转） ──
    graph.add_edge("decompose", "route")   # 拆解完成后自动进入路由
    graph.add_edge("degrade", END)         # 降级回复后结束
    graph.add_edge("synthesize", END)      # 多结果合成后结束
    graph.add_edge("answer", END)          # 单结果回答后结束
    graph.add_edge("general_reply", END)   # 通用回复后结束

    return graph


# 编译后的图实例，供 SSE 端点直接调用 astream()
agent_graph = build_agent_graph().compile()
