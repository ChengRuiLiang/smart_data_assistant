import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import settings
from app.infra.database import close_db, init_db
from app.infra.milvus import connect_milvus, disconnect_milvus
from app.infra.redis import close_redis, init_redis
from app.routers import api_registry, chat
from app.routers.internal import customer, inventory, sales

logger = logging.getLogger(__name__)

# 基础设施健康状态
_infra_status: dict[str, bool] = {"redis": False, "milvus": False}


class ApiKeyMiddleware(BaseHTTPMiddleware):
    """API Key 认证中间件。settings.api_key 为空时不启用。"""

    # 不需要认证的路径前缀
    PUBLIC_PATHS = ("/health", "/docs", "/redoc", "/openapi.json")

    async def dispatch(self, request: Request, call_next):
        if not settings.api_key:
            return await call_next(request)

        path = request.url.path
        if any(path.startswith(p) for p in self.PUBLIC_PATHS):
            return await call_next(request)

        key = request.headers.get("X-API-Key", "")
        if key != settings.api_key:
            return Response(status_code=401, content="Unauthorized")
        return await call_next(request)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application startup and shutdown.
    应用生命周期管理：启动时初始化各基础设施，关闭时释放资源。
    """
    # 启动阶段：初始化各组件
    await init_db()

    try:
        await init_redis()
        _infra_status["redis"] = True
    except Exception as e:
        logger.warning("Redis 初始化失败，降级运行: %s", e)

    try:
        await asyncio.to_thread(connect_milvus)
        _infra_status["milvus"] = True
    except Exception as e:
        logger.warning("Milvus 初始化失败，降级运行: %s", e)

    yield

    # 关闭阶段：逆序释放资源
    from app.agent.nodes.execute import close_client
    await close_client()
    await asyncio.to_thread(disconnect_milvus)
    await close_db()
    await close_redis()


app = FastAPI(
    title=settings.app_name,
    description="AI-driven data query and analysis platform",
    version="0.1.0",
    lifespan=lifespan,
)

# API Key 认证中间件
if settings.api_key:
    app.add_middleware(ApiKeyMiddleware)

# CORS 中间件
cors_origins = [o.strip() for o in settings.cors_origins.split(",")]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=cors_origins != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(api_registry.router)
app.include_router(chat.router)
app.include_router(sales.router)
app.include_router(inventory.router)
app.include_router(customer.router)


@app.get("/health")
async def health():
    """健康检查接口，反映基础设施实际状态。"""
    ok = _infra_status.get("redis") and _infra_status.get("milvus")
    return {
        "status": "ok" if ok else "degraded",
        "redis": _infra_status.get("redis", False),
        "milvus": _infra_status.get("milvus", False),
    }
