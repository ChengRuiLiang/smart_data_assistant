"""会话管理服务 — 基于Redis存储槽位、历史消息和会话锁。"""

import json
from datetime import datetime

from app.infra.redis import get_redis

SLOTS_TTL = 3600  # 槽位快照过期时间（1小时）
HISTORY_TTL = 3600
HISTORY_MAX_LEN = 10  # 保留最近10条消息（5轮对话）


async def get_slots(conversation_id: str) -> dict:
    """从Redis读取当前会话的槽位快照。"""
    r = get_redis()
    raw = await r.get(f"slots:{conversation_id}")
    if raw:
        return json.loads(raw)
    return {}


async def save_slots(conversation_id: str, slots: dict) -> None:
    """将槽位快照写入Redis，自动附带更新时间戳、轮次计数和TTL。"""
    r = get_redis()
    slots["_updated_at"] = datetime.now().isoformat()
    # 递增轮次计数，用于 turn_slots（product/customer/region）的过期清理
    current_count = int(slots.get("_turn_count", 0) or 0)
    slots["_turn_count"] = current_count + 1
    # turn_slots 超过2轮后清除
    turn_slots = {"product", "customer", "region"}
    if slots["_turn_count"] > 2:
        for key in turn_slots:
            slots.pop(key, None)
    await r.set(f"slots:{conversation_id}", json.dumps(slots, ensure_ascii=False), ex=SLOTS_TTL)


async def get_history(conversation_id: str) -> list[dict]:
    """从Redis读取最近的历史消息列表。"""
    r = get_redis()
    items = await r.lrange(f"history:{conversation_id}", 0, HISTORY_MAX_LEN - 1)
    return [json.loads(item) for item in items]


async def append_history(conversation_id: str, role: str, content: str) -> None:
    """向历史消息列表头部插入一条消息，超出上限自动裁剪。"""
    r = get_redis()
    message = json.dumps({"role": role, "content": content, "ts": datetime.now().isoformat()}, ensure_ascii=False)
    key = f"history:{conversation_id}"
    await r.lpush(key, message)
    await r.ltrim(key, 0, HISTORY_MAX_LEN - 1)
    await r.expire(key, HISTORY_TTL)


async def acquire_lock(conversation_id: str, ttl: int = 120) -> bool:
    """获取会话级锁（NX原子操作），防止同一会话并发处理。

    TTL 设为120秒，覆盖多轮LLM调用+外部API执行的耗时。
    """
    r = get_redis()
    return await r.set(f"lock:conv:{conversation_id}", "1", ex=ttl, nx=True)


async def release_lock(conversation_id: str) -> None:
    """释放会话锁。"""
    r = get_redis()
    await r.delete(f"lock:conv:{conversation_id}")


# ── 上一轮 API 调用上下文（跨轮参数继承） ────────────────────────────────────────

LAST_CTX_TTL = 3600  # 1小时过期


async def save_last_context(
    conversation_id: str,
    *,
    matched_api: str = "",
    api_params: dict | None = None,
    endpoint: str = "",
) -> None:
    """保存当前轮的 API 调用上下文，供下一轮继承。"""
    r = get_redis()
    ctx = {
        "matched_api": matched_api,
        "api_params": api_params or {},
        "endpoint": endpoint,
        "updated_at": datetime.now().isoformat(),
    }
    await r.set(
        f"last_ctx:{conversation_id}",
        json.dumps(ctx, ensure_ascii=False),
        ex=LAST_CTX_TTL,
    )


async def get_last_context(conversation_id: str) -> dict:
    """读取上一轮的 API 调用上下文。"""
    r = get_redis()
    raw = await r.get(f"last_ctx:{conversation_id}")
    if raw:
        return json.loads(raw)
    return {}


# ── 会话意图追踪器（跨轮上下文） ────────────────────────────────────────────────

INTENT_TRACKER_TTL = 3600  # 1小时过期


async def save_intent_tracker(conversation_id: str, tracker: dict) -> None:
    """保存会话级别的意图追踪器，供 context_resolve 节点下一轮读取。"""
    r = get_redis()
    tracker["updated_at"] = datetime.now().isoformat()
    await r.set(
        f"intent_tracker:{conversation_id}",
        json.dumps(tracker, ensure_ascii=False),
        ex=INTENT_TRACKER_TTL,
    )


async def get_intent_tracker(conversation_id: str) -> dict:
    """读取会话级别的意图追踪器。"""
    r = get_redis()
    raw = await r.get(f"intent_tracker:{conversation_id}")
    if raw:
        return json.loads(raw)
    return {}
