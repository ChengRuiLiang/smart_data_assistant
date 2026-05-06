"""库存数据接口（桩实现） — TODO: 替换为真实SQL Server查询。"""

from fastapi import APIRouter

from app.schemas import ApiResponse, DataBlock, FieldMeta, Summary, Visualization

router = APIRouter(prefix="/internal/inventory", tags=["internal-inventory"])


@router.get("/status", response_model=ApiResponse)
async def inventory_status(
    product: str = "",
    warehouse: str = "",
):
    """查询当前库存状态。"""
    return ApiResponse(
        status="success",
        message="查询成功",
        data=DataBlock(
            records=[
                {"product_name": "智能手环Pro", "warehouse": "华东仓", "quantity": 5200, "unit": "件", "status": "正常"},
                {"product_name": "智能手表S1", "warehouse": "华南仓", "quantity": 380, "unit": "件", "status": "偏低"},
            ],
            fields=[
                FieldMeta(name="product_name", label="产品名称", type="string"),
                FieldMeta(name="warehouse", label="仓库", type="string"),
                FieldMeta(name="quantity", label="库存数量", type="number", unit="件"),
                FieldMeta(name="unit", label="单位", type="string"),
                FieldMeta(name="status", label="库存状态", type="string"),
            ],
            summary=Summary(
                total_records=2,
                total_amount=5580.0,
                highlights=["智能手表S1库存偏低，建议补货"],
            ),
        ),
        visualization=Visualization(
            chart_type="table",
            chart_config={},
            narrative="智能手表S1库存偏低需关注",
        ),
        llm_hint="status字段表示库存充足程度",
        followups=["想看库存预警清单吗?"],
    )
