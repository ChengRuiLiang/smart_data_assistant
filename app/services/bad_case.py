"""Bad Case 记录服务 — 将路由失败、降级等场景写入数据库供后续分析。"""

import logging
import uuid

from sqlalchemy import select

from app.infra.database import DbSession
from app.models.bad_case import BadCase

logger = logging.getLogger(__name__)


async def record_bad_case(
    *,
    user_query: str,
    conversation_id: str | None = None,
    route_layer: str | None = None,
    matched_api: str | None = None,
    rag_score: float | None = None,
    failure_reason: str | None = None,
) -> None:
    """异步记录一条 bad case，失败不影响主流程。"""
    try:
        async with DbSession() as db:
            case = BadCase(
                id=str(uuid.uuid4()),
                conversation_id=conversation_id,
                user_query=user_query,
                route_layer=route_layer,
                matched_api=matched_api,
                rag_score=rag_score,
                failure_reason=failure_reason,
            )
            db.add(case)
            await db.flush()
    except Exception as e:
        logger.warning("记录bad_case失败: %s", e)
