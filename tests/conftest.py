"""测试配置：连接真实环境（MySQL + Milvus + Embedding API），无 Mock。"""

import asyncio
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, text
from sqlalchemy.ext.asyncio import AsyncSession

import app.infra.database as database
from app.infra.milvus import connect_milvus, disconnect_milvus
from app.infra.redis import init_redis, close_redis
from app.main import app
from app.models.api_registry import ApiRegistry

# ── 真实环境生命周期 ──────────────────────────────────────────────────────────


@pytest_asyncio.fixture(scope="session", autouse=True)
async def startup_services():
    """测试会话启动时连接所有基础设施（MySQL / Redis / Milvus）。"""
    # MySQL 表由 ORM 自动创建
    from app.infra.database import Base
    engine = database.get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    try:
        await init_redis()
    except Exception:
        pass

    try:
        await asyncio.to_thread(connect_milvus)
    except Exception:
        pass

    yield

    await asyncio.to_thread(disconnect_milvus)
    await close_redis()
    await database.close_db()


# ── 测试客户端 ────────────────────────────────────────────────────────────────


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient]:
    """提供连接真实环境的异步 HTTP 客户端（使用真实数据库会话）。"""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ── 测试数据清理 ──────────────────────────────────────────────────────────────

# 测试中使用的所有 API ID，用于结束后清理
_test_api_ids: list[str] = []


@pytest_asyncio.fixture(autouse=True)
async def cleanup_test_data():
    """每个测试结束后清理测试写入的 API 数据（MySQL + Milvus）。"""
    _test_api_ids.clear()
    yield
    # 清理测试产生的 API 记录
    if _test_api_ids:
        from app.services.retrieval import _milvus_delete_by_api_id
        async with database.async_session_factory() as session:
            for api_id in _test_api_ids:
                try:
                    await _milvus_delete_by_api_id(api_id)
                except Exception:
                    pass
                await session.execute(
                    delete(ApiRegistry).where(ApiRegistry.id == api_id)
                )
            await session.commit()
        _test_api_ids.clear()


def track_api_id(api_id: str):
    """注册测试 API ID，用于测试结束后自动清理。"""
    _test_api_ids.append(api_id)
