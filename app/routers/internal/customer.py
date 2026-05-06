"""客户数据接口（桩实现） — TODO: 替换为真实SQL Server查询。"""

from fastapi import APIRouter

from app.schemas import ApiResponse, DataBlock, FieldMeta, Summary, Visualization

router = APIRouter(prefix="/internal/customer", tags=["internal-customer"])


@router.get("/orders", response_model=ApiResponse)
async def customer_orders(
    customer_name: str = "",
    start_date: str = "",
    end_date: str = "",
):
    """查询客户历史订单记录。"""
    return ApiResponse(
        status="success",
        message="查询成功",
        data=DataBlock(
            records=[
                {"order_id": "ORD-2026-0001", "product_name": "智能手环Pro", "quantity": 100, "amount": 39800.00, "order_date": "2026-03-15"},
            ],
            fields=[
                FieldMeta(name="order_id", label="订单号", type="string"),
                FieldMeta(name="product_name", label="产品名称", type="string"),
                FieldMeta(name="quantity", label="数量", type="number", unit="件"),
                FieldMeta(name="amount", label="金额", type="currency", unit="元"),
                FieldMeta(name="order_date", label="下单日期", type="date"),
            ],
            summary=Summary(
                total_records=1,
                total_amount=39800.00,
                highlights=["最近一笔订单金额3.98万元"],
            ),
        ),
        visualization=Visualization(
            chart_type="table",
            chart_config={},
            narrative="客户近期订单记录",
        ),
        llm_hint="金额单位为元",
        followups=["想看客户欠款情况吗?"],
    )


@router.get("/receivables", response_model=ApiResponse)
async def customer_receivables(
    customer_name: str = "",
):
    """查询客户应收账款（逾期款项）。"""
    return ApiResponse(
        status="success",
        message="查询成功",
        data=DataBlock(
            records=[
                {"customer_name": "示例客户A", "total_receivable": 156000.00, "overdue_amount": 32000.00, "overdue_days": 45},
            ],
            fields=[
                FieldMeta(name="customer_name", label="客户名称", type="string"),
                FieldMeta(name="total_receivable", label="应收总额", type="currency", unit="元"),
                FieldMeta(name="overdue_amount", label="逾期金额", type="currency", unit="元"),
                FieldMeta(name="overdue_days", label="逾期天数", type="number", unit="天"),
            ],
            summary=Summary(
                total_records=1,
                total_amount=156000.00,
                highlights=["有3.2万元逾期超过45天"],
            ),
        ),
        visualization=Visualization(
            chart_type="table",
            chart_config={},
            narrative="客户应收账款情况",
        ),
        llm_hint="金额单位为元，逾期天数为整数",
        followups=["想看所有逾期客户吗?"],
    )
