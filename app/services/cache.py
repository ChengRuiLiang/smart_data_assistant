"""API响应缓存服务 — 基于Redis的TTL缓存。"""

import hashlib
import json

from app.infra.redis import get_redis

CACHE_TTL = 300  # 5 minutes


def _cache_key(api_id: str, params: dict) -> str:
    """根据api_id和参数字典生成缓存键，参数序列化后取MD5哈希。"""
    params_str = json.dumps(params, sort_keys=True, ensure_ascii=False)
    params_hash = hashlib.md5(params_str.encode()).hexdigest()
    return f"cache:api:{api_id}:{params_hash}"


async def get_cached(api_id: str, params: dict) -> dict | None:
    """尝试从Redis获取缓存的API响应，未命中返回None。"""
    r = get_redis()
    key = _cache_key(api_id, params)
    raw = await r.get(key)
    if raw:
        return json.loads(raw)
    return None


async def set_cached(api_id: str, params: dict, response: dict) -> None:
    """将API响应写入Redis缓存，设置TTL自动过期。"""
    r = get_redis()
    key = _cache_key(api_id, params)
    await r.set(key, json.dumps(response, ensure_ascii=False), ex=CACHE_TTL)
