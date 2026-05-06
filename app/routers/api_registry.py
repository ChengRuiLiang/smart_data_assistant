"""API注册管理及RAG检索端点。"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db
from app.schemas import (
    ApiRegistryCreate,
    ApiRegistryListResponse,
    ApiRegistryResponse,
    ApiRegistryUpdate,
    RagSearchRequest,
    RagSearchResponse,
    RagSearchResult,
)
from app.services import api_registry as service

router = APIRouter(prefix="/api/registry", tags=["api-registry"])


@router.post("", response_model=ApiRegistryResponse, status_code=201)
async def create_api(
    data: ApiRegistryCreate, db: AsyncSession = Depends(get_db)
):
    """注册新API，同时嵌入向量写入Milvus。"""
    try:
        api = await service.create_api(db, data)
        return api
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create API: {e}")


@router.get("", response_model=ApiRegistryListResponse)
async def list_apis(
    category: str | None = Query(None),
    status: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """分页查询已注册的API列表，支持按分类和状态过滤。"""
    items, total = await service.list_apis(db, category, status, page, page_size)
    return ApiRegistryListResponse(
        items=[ApiRegistryResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{api_id}", response_model=ApiRegistryResponse)
async def get_api(api_id: str, db: AsyncSession = Depends(get_db)):
    """获取单条API详情。"""
    try:
        api = await service.get_api(db, api_id)
        return api
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.put("/{api_id}", response_model=ApiRegistryResponse)
async def update_api(
    api_id: str,
    data: ApiRegistryUpdate,
    db: AsyncSession = Depends(get_db),
):
    """更新API，重新嵌入向量并同步Milvus。"""
    try:
        api = await service.update_api(db, api_id, data)
        return api
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update API: {e}")


@router.delete("/{api_id}", status_code=204)
async def delete_api(api_id: str, db: AsyncSession = Depends(get_db)):
    """删除API及其Milvus向量。"""
    try:
        await service.delete_api(db, api_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete API: {e}")


@router.post("/search", response_model=RagSearchResponse)
async def rag_search(body: RagSearchRequest):
    """BM25 + 向量混合检索（RRF融合），用于测试检索质量。"""
    try:
        hits = await service.rag_search(body.query, body.top_k)
        return RagSearchResponse(
            query=body.query,
            results=[RagSearchResult(**h) for h in hits],
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RAG search failed: {e}")
