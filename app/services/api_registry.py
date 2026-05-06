"""API注册服务 — MySQL增删改查 + Milvus向量同步。"""

import asyncio
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.llm import get_embeddings
from app.models.api_registry import ApiRegistry
from app.schemas import ApiRegistryCreate, ApiRegistryUpdate

EMBEDDING_TEXT_MAX_LEN = 4000


# ── Embedding text construction ──────────────────────────────────────────────


def build_embedding_text(api: ApiRegistry) -> str:
    """拼接用于向量嵌入的文本，包含API名称、功能描述、示例问题和标签。"""
    parts = [
        f"API名称: {api.name}",
        f"功能: {api.description}",
    ]
    if api.example_questions:
        parts.append(f"用户可能这样问: {'; '.join(api.example_questions)}")
    if api.tags:
        parts.append(f"标签: {', '.join(api.tags)}")
    text = "\n".join(parts)
    if len(text) > EMBEDDING_TEXT_MAX_LEN:
        text = text[:EMBEDDING_TEXT_MAX_LEN]
    return text


# ── CRUD operations ──────────────────────────────────────────────────────────


async def create_api(db: AsyncSession, data: ApiRegistryCreate) -> ApiRegistry:
    """创建API：写入MySQL并生成向量嵌入插入Milvus。"""
    from app.services.retrieval import _milvus_insert

    existing = await db.get(ApiRegistry, data.id)
    if existing:
        raise ValueError(f"API with id '{data.id}' already exists")

    api = ApiRegistry(**data.model_dump())
    db.add(api)
    await db.flush()
    await db.refresh(api)  # 刷新 ORM 对象，加载服务端生成的 created_at/updated_at

    text = build_embedding_text(api)
    embeddings = get_embeddings()
    try:
        # 在线程中执行同步的embedding调用，避免阻塞事件循环
        embedding_vector = await asyncio.to_thread(embeddings.embed_query, text)
        await _milvus_insert(
            text, embedding_vector, api.id, api.name, api.category
        )
    except Exception:
        await db.rollback()
        raise

    return api


async def update_api(
    db: AsyncSession, api_id: str, data: ApiRegistryUpdate
) -> ApiRegistry:
    """更新API：修改MySQL记录，删除旧向量并重新生成嵌入写入Milvus。"""
    from app.services.retrieval import _milvus_delete_by_api_id, _milvus_insert

    api = await db.get(ApiRegistry, api_id)
    if not api:
        raise ValueError(f"API '{api_id}' not found")

    update_data = data.model_dump(exclude_unset=True)
    if not update_data:
        return api

    for field, value in update_data.items():
        setattr(api, field, value)
    api.version += 1
    api.updated_at = datetime.now()  # 显式设置更新时间（SQLite 不支持 onupdate）
    await db.flush()
    await db.refresh(api)  # 刷新 ORM 对象，确保所有字段（含服务端默认值）已加载
    await _milvus_delete_by_api_id(api_id)

    text = build_embedding_text(api)
    embeddings = get_embeddings()
    embedding_vector = await asyncio.to_thread(embeddings.embed_query, text)
    await _milvus_insert(text, embedding_vector, api.id, api.name, api.category)

    return api


async def delete_api(db: AsyncSession, api_id: str) -> None:
    """删除API：先清理Milvus向量，再删除MySQL记录。"""
    from app.services.retrieval import _milvus_delete_by_api_id

    api = await db.get(ApiRegistry, api_id)
    if not api:
        raise ValueError(f"API '{api_id}' not found")

    await _milvus_delete_by_api_id(api_id)
    await db.delete(api)


async def get_api(db: AsyncSession, api_id: str) -> ApiRegistry:
    """根据ID查询单条API记录。"""
    result = await db.execute(select(ApiRegistry).where(ApiRegistry.id == api_id))
    api = result.scalar_one_or_none()
    if not api:
        raise ValueError(f"API '{api_id}' not found")
    return api


async def list_apis(
    db: AsyncSession,
    category: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[ApiRegistry], int]:
    """分页查询API列表，支持按分类和状态过滤。返回(记录列表, 总数)。"""
    query = select(ApiRegistry)
    count_query = select(func.count(ApiRegistry.id))

    if category:
        query = query.where(ApiRegistry.category == category)
        count_query = count_query.where(ApiRegistry.category == category)
    if status:
        query = query.where(ApiRegistry.status == status)
        count_query = count_query.where(ApiRegistry.status == status)

    total_result = await db.execute(count_query)
    total = total_result.scalar_one()

    query = query.order_by(ApiRegistry.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    items = list(result.scalars().all())

    return items, total


# ── Hybrid search (delegates to retrieval service) ───────────────────────────


async def rag_search(query: str, top_k: int = 3) -> list[dict]:
    """混合检索入口：委托retrieval服务执行BM25 + 向量搜索并RRF融合排序。"""
    from app.services.retrieval import hybrid_search

    return await hybrid_search(query, top_k=top_k)
