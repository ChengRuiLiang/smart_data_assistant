from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.database import get_session
from app.infra.redis import get_redis


async def get_db(session: AsyncSession = Depends(get_session)):
    """FastAPI 依赖：注入数据库会话，路由通过 Depends(get_db) 使用。"""
    return session


def get_cache():
    """FastAPI 依赖：注入 Redis 客户端实例。"""
    return get_redis()
