"""SSE流式聊天端点 — 运行LangGraph智能体并推送事件流。"""

from fastapi import APIRouter
from sse_starlette.sse import EventSourceResponse

from app.agent.graph import agent_graph
from app.schemas import ChatEvent, ChatRequest

router = APIRouter(prefix="/api", tags=["chat"])

# 节点名称 → 前端展示标签
NODE_LABELS = {
    "context_resolve": "分析上下文",
    "intent_parse": "理解您的问题",
    "decompose": "分析复杂查询",
    "route": "匹配数据源",
    "slot_fill": "分析查询条件",
    "clarify": "确认查询细节",
    "execute": "获取数据",
    "synthesize": "整合多维度数据",
    "answer": "生成回答",
    "degrade": "处理中",
    "general_reply": "理解您的问题",
}


@router.post("/chat")
async def chat(request: ChatRequest):
    """SSE流式聊天接口。接收用户消息，运行LangGraph智能体，将节点事件流式返回。"""

    async def event_generator():
        from app.services.session import acquire_lock, release_lock
        if request.conversation_id and not await acquire_lock(request.conversation_id):
            yield {
                "event": "error",
                "data": ChatEvent(event="error", data="请求处理中，请稍候").model_dump_json(),
            }
            return

        try:
            async for event in _run_graph(request):
                yield event
        finally:
            if request.conversation_id:
                await release_lock(request.conversation_id)

    return EventSourceResponse(event_generator())


async def _run_graph(request: ChatRequest):
    """执行 LangGraph 并流式返回事件。"""
    initial_state = {
        "conversation_id": request.conversation_id,
        "user_id": request.user_id,
        "user_query": request.message,
        "errors": [],
    }

    final_answer = None

    try:
        async for event in agent_graph.astream(initial_state, stream_mode="updates"):
            for node_name, node_output in event.items():
                label = NODE_LABELS.get(node_name, node_name)

                # 过滤内部字段，避免泄露给前端
                safe_output = {}
                if isinstance(node_output, dict):
                    _INTERNAL_KEYS = {
                        "errors", "matched_api", "matched_api_endpoint", "matched_api_schema",
                        "api_params", "rag_score", "route_confidence", "api_responses",
                        "needs_clarification", "clarification_question", "sub_task_routes",
                        "sub_tasks", "intent", "history",
                        "turn_type", "resolved_query", "category_hint", "prev_api_params",
                    }
                    safe_output = {k: v for k, v in node_output.items() if k not in _INTERNAL_KEYS}
                else:
                    safe_output = {"raw": str(node_output)}

                chat_event = ChatEvent(
                    event="thinking",
                    node=node_name,
                    data={"label": label, **safe_output},
                )
                yield {"event": chat_event.event, "data": chat_event.model_dump_json()}

                if node_name in ("answer", "synthesize", "clarify", "degrade", "general_reply") and isinstance(node_output, dict):
                    answer = node_output.get("answer")
                    if answer:
                        final_answer = answer

        if final_answer and request.conversation_id:
            try:
                from app.services.session import append_history
                await append_history(request.conversation_id, "assistant", final_answer)
            except Exception:
                pass

        yield {
            "event": "done",
            "data": ChatEvent(event="done", data="").model_dump_json(),
        }

    except Exception as e:
        yield {
            "event": "error",
            "data": ChatEvent(event="error", data=str(e)).model_dump_json(),
        }
