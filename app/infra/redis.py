import redis.asyncio as aioredis

from app.config import settings

# 全局 Redis 客户端实例，在应用 lifespan 中初始化
redis_client: aioredis.Redis | None = None


async def init_redis() -> aioredis.Redis:
    """Create and return the Redis client.
    创建并返回 Redis 客户端，通过 ping 检测连接是否可用。
    """
    global redis_client
    redis_client = aioredis.from_url(
        settings.redis_url,
        decode_responses=True,  # 自动将 bytes 解码为 str
    )
    await redis_client.ping()  # 验证连接可用性
    return redis_client


def get_redis() -> aioredis.Redis:
    """Dependency: get the Redis client.
    获取 Redis 客户端依赖，未初始化时抛出异常。
    """
    if redis_client is None:
        raise RuntimeError("Redis client not initialized. Call init_redis() first.")
    return redis_client


async def close_redis() -> None:
    """Close the Redis connection on shutdown.
    关闭 Redis 连接并清理全局引用。
    """
    global redis_client
    if redis_client is not None:
        await redis_client.aclose()
        redis_client = None
