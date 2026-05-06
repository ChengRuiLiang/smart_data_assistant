import threading

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

# 延迟初始化：引擎和会话工厂在首次使用时创建，确保绑定到正确的事件循环
_engine = None
async_session_factory = None
_engine_lock = threading.Lock()


def _ensure_engine():
    """确保引擎在当前事件循环中初始化（避免跨循环绑定问题）。"""
    global _engine, async_session_factory
    if _engine is None:
        with _engine_lock:
            if _engine is None:
                _engine = create_async_engine(
                    settings.mysql_url,
                    echo=settings.debug,
                    pool_size=10,        # 连接池常驻连接数
                    max_overflow=20,     # 超出 pool_size 时最多额外创建的连接数
                    pool_recycle=3600,   # 连接回收时间（秒），避免 MySQL 超时断开
                )
                async_session_factory = async_sessionmaker(
                    _engine, class_=AsyncSession, expire_on_commit=False
                )
    return _engine


def get_engine():
    """获取异步数据库引擎（延迟创建）。"""
    return _ensure_engine()


class Base(DeclarativeBase):
    """所有 ORM 模型的基类"""
    pass


async def get_session() -> AsyncSession:
    """Dependency: yield an async database session.
    异步数据库会话依赖，自动提交/回滚事务。仅供 FastAPI Depends() 使用。
    """
    _ensure_engine()
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


class DbSession:
    """非 FastAPI 场景的数据库会话上下文管理器。

    用法:
        async with DbSession() as db:
            result = await db.execute(...)
    """

    def __init__(self):
        _ensure_engine()

    async def __aenter__(self) -> AsyncSession:
        self._session = async_session_factory()
        return self._session

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            await self._session.rollback()
        else:
            await self._session.commit()
        await self._session.close()


async def init_db() -> None:
    """Create all tables (for development). In production use migrations.
    初始化数据库表结构（仅开发环境使用，生产环境应使用迁移工具）。
    """
    engine = _ensure_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_db() -> None:
    """Dispose the engine on shutdown.
    关闭数据库引擎，释放所有连接池资源。
    """
    global _engine
    if _engine is not None:
        await _engine.dispose()
        _engine = None
