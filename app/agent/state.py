"""Agent 全局状态定义。

定义 LangGraph StateGraph 中所有节点共享的状态字典 AgentState。
每个节点从 state 中读取所需字段，处理后将结果写入 state，供下游节点使用。

设计原则：
- total=False：所有字段均可缺省，节点只关心自己需要的字段
- 字段按 pipeline 阶段分组：输入 → 上下文分析 → 意图 → 路由 → 槽位 → 执行 → 输出
- 错误字段 errors 贯穿全流程，任何节点均可追加错误信息
"""

from __future__ import annotations

from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    """LangGraph 全局状态：在所有图节点间流转的数据载体。

    total=False 表示所有字段均可缺省，节点通过 state.get() 安全读取。
    字段按 pipeline 阶段组织，每个阶段的节点负责填充对应字段。
    """

    # ── 输入（由 chat router 从 HTTP 请求构造） ──────────────────────────────────
    conversation_id: str           # 会话唯一标识，用于 Redis 存取上下文
    user_id: str                   # 用户标识，预留用于权限控制和个性化
    user_query: str                # 当前用户输入的原始文本
    history: list[dict[str, str]]  # 最近 N 轮对话历史，由 context_resolve 从 Redis 加载

    # ── 上下文分析结果（context_resolve 填充） ─────────────────────────────────
    turn_type: str                 # 对话类型: "new_topic" | "follow_up" | "param_refinement" | "correction"
    resolved_query: str            # LLM 改写后的完整查询（已完成指代消解、省略补全）
    category_hint: str             # 推断的业务分类（如 "sales"、"contract"），供 RAG category 过滤
    prev_api_params: dict[str, Any]  # 上一轮查询的 API 参数，用于 param_refinement 时合并

    # ── 意图解析结果（intent_parse 填充） ─────────────────────────────────────
    intent: str                    # 意图分类: "simple" | "complex" | "ambiguous" | "general"
    needs_clarification: bool      # 是否需要向用户追问（由 slot_fill 判断并设置）

    # ── 任务拆解结果（complex 意图时由 decompose 填充） ─────────────────────────
    sub_tasks: list[dict[str, Any]]  # 子任务列表: [{query: str, api_hint: str, depends_on: list[int]}]

    # ── 路由匹配结果（route 填充） ────────────────────────────────────────────
    matched_api: str               # RAG 匹配到的 API ID（如 "sales_by_product"）
    matched_api_endpoint: str      # API 调用地址（由 slot_fill/execute 从 DB 加载填充）
    matched_api_schema: dict[str, Any]  # 匹配 API 的 input_schema，驱动槽位提取
    rag_score: float               # RAG 检索相关度得分（WeightedRanker 输出 0~1）
    route_confidence: str          # 置信度: "high" (≥0.5) | "medium" (0.3~0.5) | "low" (<0.3)
    sub_task_routes: list[dict[str, Any]]  # 复杂意图每个子任务的独立路由结果

    # ── 动态槽位（slot_fill 填充） ────────────────────────────────────────────
    api_params: dict[str, Any]     # 根据 matched API 的 input_schema 动态提取的参数
    clarification_question: str    # 追问话术（缺失必填参数时由 LLM 生成）

    # ── 执行结果（execute 填充） ──────────────────────────────────────────────
    api_responses: list[dict[str, Any]]  # 外部 API 原始返回列表（已归一化为内部格式）

    # ── 最终输出（answer / synthesize 填充） ──────────────────────────────────
    answer: str                    # LLM 生成的自然语言回答
    structured_data: dict[str, Any]  # 结构化数据（records + fields + visualization），供前端渲染
    followups: list[str]           # 推荐的追问列表，引导用户深入探索

    # ── 错误追踪 ─────────────────────────────────────────────────────────────
    errors: list[str]              # 各节点产生的错误信息，贯穿全流程
