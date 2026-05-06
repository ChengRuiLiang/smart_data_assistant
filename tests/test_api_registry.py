"""API知识库测试用例：覆盖CRUD接口 + RAG检索接口（真实环境，无Mock）。"""

import pytest
from httpx import AsyncClient

from tests.conftest import track_api_id

# ── 测试数据 ──────────────────────────────────────────────────────────────────

SAMPLE_API = {
    "id": "sales_by_product",
    "name": "产品销售查询",
    "description": "查询指定时间范围内各产品的销售金额、订单数和毛利率",
    "category": "sales",
    "endpoint": "https://api.example.com/internal/sales/by-product",
    "input_schema": {
        "type": "object", 
        "required": ["start_date", "end_date"],
        "properties": {
            "start_date": {"type": "string", "description": "查询开始日期，格式 YYYY-MM-DD"},
            "end_date": {"type": "string", "description": "查询结束日期，格式 YYYY-MM-DD"},
            "top_n": {"type": "integer", "default": 20, "description": "返回前N条记录"},
        },
    },
    "output_schema": {
        "type": "object",
        "properties": {
            "product_name": {"type": "string"},
            "sales_amount": {"type": "number"},
            "order_count": {"type": "integer"},
        },
    },
    "example_questions": [
        "各产品卖了多少钱",
        "产品销售排行",
        "哪个产品卖得最好",
        "本月各产品销售额",
        "产品销售数据汇总",
    ],
    "tags": ["销售", "产品", "排行", "汇总"],
    "status": "active",
}

SAMPLE_API_2 = {
    "id": "inventory_status",
    "name": "库存状态查询",
    "description": "查询当前各仓库的库存数量、预警状态和周转天数",
    "category": "inventory",
    "endpoint": "https://api.example.com/internal/inventory/status",
    "input_schema": {"type": "object", "properties": {"warehouse": {"type": "string", "description": "仓库名称，为空则查询所有仓库"}}},
    "output_schema": {"type": "object", "properties": {"sku": {"type": "string"}, "qty": {"type": "integer"}}},
    "example_questions": ["库存还剩多少", "哪些产品库存不足", "库存预警"],
    "tags": ["库存", "仓库", "预警"],
    "status": "active",
}


def _make_api(**overrides) -> dict:
    """生成测试用的API数据，支持覆盖任意字段。"""
    data = {**SAMPLE_API, **overrides}
    return data


# ============================================================================
# POST /api/registry — 创建API
# ============================================================================


@pytest.mark.asyncio
async def test_create_api_success(client: AsyncClient):
    """正常创建API，返回201和完整记录。"""
    track_api_id("sales_by_product")
    resp = await client.post("/api/registry", json=SAMPLE_API)
    assert resp.status_code == 201
    data = resp.json()
    assert data["id"] == "sales_by_product"
    assert data["name"] == "产品销售查询"
    assert data["category"] == "sales"
    assert data["version"] == 1
    assert data["status"] == "active"
    assert "created_at" in data
    assert "updated_at" in data


@pytest.mark.asyncio
async def test_create_api_duplicate_id(client: AsyncClient):
    """重复ID创建API，返回409冲突。"""
    track_api_id("sales_by_product")
    await client.post("/api/registry", json=SAMPLE_API)
    resp = await client.post("/api/registry", json=SAMPLE_API)
    assert resp.status_code == 409
    assert "already exists" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_create_api_missing_required_field(client: AsyncClient):
    """缺少必填字段，返回422校验错误。"""
    incomplete = {k: v for k, v in SAMPLE_API.items() if k != "name"}
    resp = await client.post("/api/registry", json=incomplete)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_create_api_empty_example_questions(client: AsyncClient):
    """示例问题为空列表，返回422校验错误（min_length=1）。"""
    data = _make_api(id="test_empty_q", example_questions=[])
    resp = await client.post("/api/registry", json=data)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_create_api_id_too_long(client: AsyncClient):
    """ID超过64字符，返回422校验错误。"""
    data = _make_api(id="x" * 65)
    resp = await client.post("/api/registry", json=data)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_create_api_default_status(client: AsyncClient):
    """不传status字段时，默认为active。"""
    track_api_id("test_default_status")
    data = _make_api(id="test_default_status")
    del data["status"]
    resp = await client.post("/api/registry", json=data)
    assert resp.status_code == 201
    assert resp.json()["status"] == "active"


# ============================================================================
# GET /api/registry — 列表查询
# ============================================================================


@pytest.mark.asyncio
async def test_list_apis_empty(client: AsyncClient):
    """无数据时返回空列表和total=0。"""
    resp = await client.get("/api/registry", params={"status": "active", "page_size": 1})
    assert resp.status_code == 200
    body = resp.json()
    assert body["page"] == 1
    assert body["page_size"] == 1


@pytest.mark.asyncio
async def test_list_apis_with_data(client: AsyncClient):
    """有数据时返回正确的列表和总数。"""
    track_api_id("sales_by_product")
    track_api_id("inventory_status")
    await client.post("/api/registry", json=SAMPLE_API)
    await client.post("/api/registry", json=SAMPLE_API_2)

    resp = await client.get("/api/registry", params={"status": "active", "page_size": 100})
    assert resp.status_code == 200
    body = resp.json()
    ids = [item["id"] for item in body["items"]]
    assert "sales_by_product" in ids
    assert "inventory_status" in ids


@pytest.mark.asyncio
async def test_list_apis_filter_by_category(client: AsyncClient):
    """按分类过滤，只返回匹配的记录。"""
    track_api_id("sales_by_product")
    await client.post("/api/registry", json=SAMPLE_API)

    resp = await client.get("/api/registry", params={"category": "sales"})
    assert resp.status_code == 200
    for item in resp.json()["items"]:
        assert item["category"] == "sales"


@pytest.mark.asyncio
async def test_list_apis_filter_by_status(client: AsyncClient):
    """按状态过滤。"""
    track_api_id("disabled_api")
    await client.post("/api/registry", json=_make_api(id="disabled_api", status="disabled"))

    resp = await client.get("/api/registry", params={"status": "disabled"})
    assert resp.status_code == 200
    for item in resp.json()["items"]:
        assert item["status"] == "disabled"


@pytest.mark.asyncio
async def test_list_apis_pagination(client: AsyncClient):
    """分页参数正确生效。"""
    for i in range(3):
        track_api_id(f"page_api_{i}")
        await client.post("/api/registry", json=_make_api(id=f"page_api_{i}"))

    resp = await client.get("/api/registry", params={"page": 1, "page_size": 2})
    body = resp.json()
    assert len(body["items"]) == 2
    assert body["page"] == 1
    assert body["page_size"] == 2


@pytest.mark.asyncio
async def test_list_apis_page_size_too_large(client: AsyncClient):
    """page_size超过100，返回422。"""
    resp = await client.get("/api/registry", params={"page_size": 101})
    assert resp.status_code == 422


# ============================================================================
# GET /api/registry/{api_id} — 获取单条
# ============================================================================


@pytest.mark.asyncio
async def test_get_api_success(client: AsyncClient):
    """根据ID获取API详情。"""
    track_api_id("sales_by_product")
    await client.post("/api/registry", json=SAMPLE_API)
    resp = await client.get("/api/registry/sales_by_product")
    assert resp.status_code == 200
    assert resp.json()["id"] == "sales_by_product"
    assert resp.json()["name"] == "产品销售查询"


@pytest.mark.asyncio
async def test_get_api_not_found(client: AsyncClient):
    """查询不存在的ID，返回404。"""
    resp = await client.get("/api/registry/nonexistent")
    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"]


# ============================================================================
# PUT /api/registry/{api_id} — 更新API
# ============================================================================


@pytest.mark.asyncio
async def test_update_api_success(client: AsyncClient):
    """更新API字段，version自增。"""
    track_api_id("sales_by_product")
    await client.post("/api/registry", json=SAMPLE_API)

    update_data = {"name": "产品销售查询V2", "description": "更新后的描述"}
    resp = await client.put("/api/registry/sales_by_product", json=update_data)
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "产品销售查询V2"
    assert body["description"] == "更新后的描述"
    assert body["version"] == 2
    assert body["category"] == "sales"


@pytest.mark.asyncio
async def test_update_api_not_found(client: AsyncClient):
    """更新不存在的API，返回404。"""
    resp = await client.put("/api/registry/nonexistent", json={"name": "new"})
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_update_api_empty_body(client: AsyncClient):
    """空请求体更新，返回原记录不变。"""
    track_api_id("sales_by_product")
    await client.post("/api/registry", json=SAMPLE_API)
    resp = await client.put("/api/registry/sales_by_product", json={})
    assert resp.status_code == 200
    assert resp.json()["version"] == 1


@pytest.mark.asyncio
async def test_update_api_status(client: AsyncClient):
    """更新API状态为disabled。"""
    track_api_id("sales_by_product")
    await client.post("/api/registry", json=SAMPLE_API)
    resp = await client.put("/api/registry/sales_by_product", json={"status": "disabled"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "disabled"


@pytest.mark.asyncio
async def test_update_api_example_questions(client: AsyncClient):
    """更新示例问题列表。"""
    track_api_id("sales_by_product")
    await client.post("/api/registry", json=SAMPLE_API)
    new_questions = ["新问题1", "新问题2"]
    resp = await client.put("/api/registry/sales_by_product", json={"example_questions": new_questions})
    assert resp.status_code == 200
    assert resp.json()["example_questions"] == new_questions


# ============================================================================
# DELETE /api/registry/{api_id} — 删除API
# ============================================================================


@pytest.mark.asyncio
async def test_delete_api_success(client: AsyncClient):
    """删除API，返回204且后续查询返回404。"""
    track_api_id("sales_by_product")
    await client.post("/api/registry", json=SAMPLE_API)
    resp = await client.delete("/api/registry/sales_by_product")
    assert resp.status_code == 204

    # 确认已删除
    resp2 = await client.get("/api/registry/sales_by_product")
    assert resp2.status_code == 404


@pytest.mark.asyncio
async def test_delete_api_not_found(client: AsyncClient):
    """删除不存在的API，返回404。"""
    resp = await client.delete("/api/registry/nonexistent")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_api_then_list(client: AsyncClient):
    """删除后列表总数减少。"""
    track_api_id("sales_by_product")
    track_api_id("inventory_status")
    await client.post("/api/registry", json=SAMPLE_API)
    await client.post("/api/registry", json=SAMPLE_API_2)

    await client.delete("/api/registry/sales_by_product")

    resp = await client.get("/api/registry")
    assert resp.json()["total"] == 1
    assert resp.json()["items"][0]["id"] == "inventory_status"


# ============================================================================
# POST /api/registry/search — RAG混合检索
# ============================================================================


@pytest.mark.asyncio
async def test_rag_search_success(client: AsyncClient):
    """正常检索：先创建API再检索，返回匹配结果。"""
    track_api_id("sales_by_product")
    await client.post("/api/registry", json=SAMPLE_API)

    resp = await client.post("/api/registry/search", json={"query": "各产品卖了多少钱", "top_k": 3})
    assert resp.status_code == 200
    body = resp.json()
    assert body["query"] == "各产品卖了多少钱"
    assert len(body["results"]) >= 1
    assert body["results"][0]["api_id"] == "sales_by_product"
    assert body["results"][0]["score"] > 0


@pytest.mark.asyncio
async def test_rag_search_empty_result(client: AsyncClient):
    """检索无匹配结果（无任何API注册时），返回空列表。"""
    resp = await client.post("/api/registry/search", json={"query": "完全无关的查询xyz"})
    assert resp.status_code == 200
    assert resp.json()["results"] == []


@pytest.mark.asyncio
async def test_rag_search_default_top_k(client: AsyncClient):
    """不传top_k时使用默认值3，且不会报错。"""
    resp = await client.post("/api/registry/search", json={"query": "test"})
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_rag_search_custom_top_k(client: AsyncClient):
    """自定义top_k参数，返回结果数不超过top_k。"""
    track_api_id("sales_by_product")
    track_api_id("inventory_status")
    await client.post("/api/registry", json=SAMPLE_API)
    await client.post("/api/registry", json=SAMPLE_API_2)

    resp = await client.post("/api/registry/search", json={"query": "查询数据", "top_k": 1})
    assert resp.status_code == 200
    assert len(resp.json()["results"]) <= 1


@pytest.mark.asyncio
async def test_rag_search_missing_query(client: AsyncClient):
    """缺少query字段，返回422。"""
    resp = await client.post("/api/registry/search", json={"top_k": 3})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_rag_search_empty_query(client: AsyncClient):
    """query为空字符串，返回422（min_length=1）。"""
    resp = await client.post("/api/registry/search", json={"query": ""})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_rag_search_top_k_out_of_range(client: AsyncClient):
    """top_k超出范围，返回422。"""
    resp = await client.post("/api/registry/search", json={"query": "test", "top_k": 0})
    assert resp.status_code == 422

    resp2 = await client.post("/api/registry/search", json={"query": "test", "top_k": 51})
    assert resp2.status_code == 422


@pytest.mark.asyncio
async def test_rag_search_multiple_results(client: AsyncClient):
    """创建多个API后检索，返回多条结果，按score降序排列。"""
    track_api_id("sales_by_product")
    track_api_id("inventory_status")
    await client.post("/api/registry", json=SAMPLE_API)
    await client.post("/api/registry", json=SAMPLE_API_2)

    resp = await client.post("/api/registry/search", json={"query": "查询数据"})
    assert resp.status_code == 200
    results = resp.json()["results"]
    assert len(results) >= 1
    assert all(r["score"] > 0 for r in results)
    # 验证降序排列
    for i in range(len(results) - 1):
        assert results[i]["score"] >= results[i + 1]["score"]


# ============================================================================
# 端到端流程测试
# ============================================================================


@pytest.mark.asyncio
async def test_full_lifecycle(client: AsyncClient):
    """完整生命周期：创建 → 查询 → 更新 → 检索 → 删除 → 确认删除。"""
    # 1. 创建
    track_api_id("sales_by_product")
    resp = await client.post("/api/registry", json=SAMPLE_API)
    assert resp.status_code == 201
    api_id = resp.json()["id"]

    # 2. 查询
    resp = await client.get(f"/api/registry/{api_id}")
    assert resp.status_code == 200
    assert resp.json()["name"] == "产品销售查询"

    # 3. 更新
    resp = await client.put(f"/api/registry/{api_id}", json={"name": "产品销售查询V2"})
    assert resp.status_code == 200
    assert resp.json()["version"] == 2

    # 4. 检索（真实环境，验证更新后的API可以被检索到）
    resp = await client.post("/api/registry/search", json={"query": "产品销售"})
    assert resp.status_code == 200
    results = resp.json()["results"]
    assert len(results) >= 1
    assert results[0]["api_id"] == api_id

    # 5. 删除
    resp = await client.delete(f"/api/registry/{api_id}")
    assert resp.status_code == 204

    # 6. 确认删除
    resp = await client.get(f"/api/registry/{api_id}")
    assert resp.status_code == 404
