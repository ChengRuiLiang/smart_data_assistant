"""销售数据接口（桩实现） — TODO: 替换为真实SQL Server查询。"""

from fastapi import APIRouter

from app.schemas import ApiResponse, DataBlock, FieldMeta, Summary, Visualization

router = APIRouter(prefix="/internal/sales", tags=["internal-sales"])


@router.get("/by-product", response_model=ApiResponse)
async def sales_by_product(
    start_date: str = "",
    end_date: str = "",
    top_n: int = 20,
):
    """按产品分组查询销售数据。"""
    return ApiResponse(
        status="success",
        message="查询成功",
        data=DataBlock(
            records=[
                {"product_name": "智能手环Pro", "sales_amount": 1258600.00, "order_count": 3200, "gross_margin": 0.352},
                {"product_name": "智能手表S1", "sales_amount": 986400.00, "order_count": 2100, "gross_margin": 0.285},
            ],
            fields=[
                FieldMeta(name="product_name", label="产品名称", type="string"),
                FieldMeta(name="sales_amount", label="销售金额", type="currency", unit="元"),
                FieldMeta(name="order_count", label="订单数", type="number", unit="单"),
                FieldMeta(name="gross_margin", label="毛利率", type="percent", note="小数,0.352=35.2%"),
            ],
            summary=Summary(
                total_records=2,
                total_amount=2245000.00,
                highlights=["智能手环Pro以125.86万元排名第一"],
            ),
        ),
        visualization=Visualization(
            chart_type="bar",
            chart_config={"x": "product_name", "y": "sales_amount"},
            narrative="智能手环Pro领跑产品销售",
        ),
        llm_hint="按销售额降序排列，毛利率为小数形式",
        followups=["想看月度趋势吗?", "要对比去年吗?"],
    )


@router.get("/trend", response_model=ApiResponse)
async def sales_trend(
    start_date: str = "",
    end_date: str = "",
    granularity: str = "month",
):
    """查询销售额时间趋势。"""
    return ApiResponse(
        status="success",
        message="查询成功",
        data=DataBlock(
            records=[
                {"period": "2026-01", "sales_amount": 856000.00},
                {"period": "2026-02", "sales_amount": 923000.00},
                {"period": "2026-03", "sales_amount": 1045000.00},
            ],
            fields=[
                FieldMeta(name="period", label="时间段", type="string"),
                FieldMeta(name="sales_amount", label="销售金额", type="currency", unit="元"),
            ],
            summary=Summary(
                total_records=3,
                total_amount=2824000.00,
                highlights=["3月销售额环比增长13.2%"],
            ),
        ),
        visualization=Visualization(
            chart_type="line",
            chart_config={"x": "period", "y": "sales_amount"},
            narrative="Q1销售呈稳步上升趋势",
        ),
        llm_hint="按时间升序排列",
        followups=["想看同比数据吗?"],
    )
