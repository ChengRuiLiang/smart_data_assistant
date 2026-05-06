from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


# ── Field metadata (models understand data through this) ──
class FieldMeta(BaseModel):
    """字段元数据：描述数据字段的类型、单位等信息，供前端渲染和LLM解读数据。"""

    name: str = Field(..., description="字段名")
    label: str = Field(..., description="中文名")
    type: str = Field(..., description="类型: string/number/currency/percent/date")
    unit: str | None = Field(None, description="单位, 如 元/kg/件")
    note: str | None = Field(None, description="补充说明, 如 '小数,0.35=35%'")


# ── Summary block ──
class Summary(BaseModel):
    """数据摘要：对查询结果的概括性统计。"""

    total_records: int = 0  # 总记录数
    total_amount: float | None = None  # 总金额（部分查询无金额字段）
    highlights: list[str] = Field(default_factory=list)  # 关键发现/亮点


# ── Data block ──
class DataBlock(BaseModel):
    """数据块：包含原始记录、字段元数据和汇总信息。"""

    records: list[dict] = Field(default_factory=list)  # 查询返回的记录列表
    fields: list[FieldMeta] = Field(default_factory=list)  # 字段描述，与records中的key对应
    summary: Summary = Field(default_factory=Summary)


# ── Visualization config ──
class Visualization(BaseModel):
    """可视化配置：指定图表类型、配置和叙述文本。"""

    chart_type: str = Field("table", description="图表类型: bar/line/pie/table")
    chart_config: dict = Field(default_factory=dict)  # ECharts等图表库的配置项
    narrative: str = Field("", description="一句话叙述")  # 数据的自然语言摘要


# ── Standard API response contract ──
class ApiResponse(BaseModel):
    """标准API响应：统一所有数据查询接口的返回格式。"""

    status: str = "success"
    message: str = "查询成功"
    data: DataBlock = Field(default_factory=DataBlock)
    visualization: Visualization = Field(default_factory=Visualization)
    llm_hint: str = Field("", description="提示模型如何解读数据")  # 供LLM后续生成自然语言回答
    followups: list[str] = Field(default_factory=list, description="建议追问")  # 系统推荐的下一步问题


# ── Slot snapshot ──
class TimeRange(BaseModel):
    """时间范围：包含起止时间和展示文本。"""

    start: str = ""
    end: str = ""
    display: str = ""  # 前端展示用，如"2024年第一季度"


class SlotSnapshot(BaseModel):
    """槽位快照：当前对话中已解析的查询参数集合。"""

    time_range: TimeRange | None = None
    product: str | None = None
    customer: str | None = None
    region: str | None = None
    metric: str | None = None
    top_n: int | None = None
    sort: str | None = None  # 排序方式，如 asc/desc
    turn_count: int = 0  # 当前会话轮次计数


# ── Chat request / response ──
class ChatRequest(BaseModel):
    conversation_id: str = Field(..., description="会话ID")
    user_id: str = Field(..., description="用户ID")
    message: str = Field(..., description="用户消息")


class ChatEvent(BaseModel):
    """SSE事件：通过Server-Sent Events推送给客户端的单个事件。"""

    event: str = Field(..., description="事件类型: thinking/routing/answering/done/error")
    node: str | None = Field(None, description="当前执行的节点名")
    data: dict | str = Field(default_factory=dict)  # 事件携带的数据负载


# ── API Registry CRUD ──
class ApiRegistryCreate(BaseModel):
    """创建API的请求体"""

    id: str = Field(..., max_length=64, description="API唯一标识，如 sales_by_product")
    name: str = Field(..., max_length=128, description="API显示名称")
    description: str = Field(..., description="API功能的自然语言描述")
    category: str | None = Field(None, max_length=64, description="分类: sales/inventory/customer/finance")
    endpoint: str = Field(..., max_length=255, description="外部API地址")
    input_schema: dict = Field(..., description="输入参数schema (JSON)")
    output_schema: dict = Field(..., description="输出字段schema (JSON)")
    example_questions: list[str] = Field(..., min_length=1, description="示例用户问题，用于RAG检索")
    tags: list[str] | None = Field(None, description="标签/关键词")
    status: str = Field("active", description="状态: active 或 disabled")


class ApiRegistryUpdate(BaseModel):
    """更新API的请求体，所有字段可选"""

    name: str | None = Field(None, max_length=128)
    description: str | None = None
    category: str | None = None
    endpoint: str | None = Field(None, max_length=255)
    input_schema: dict | None = None
    output_schema: dict | None = None
    example_questions: list[str] | None = None
    tags: list[str] | None = None
    status: str | None = None


class ApiRegistryResponse(BaseModel):
    """单条API响应"""

    id: str
    name: str
    description: str
    category: str | None
    endpoint: str
    input_schema: dict
    output_schema: dict
    example_questions: list
    tags: list | None
    status: str
    version: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ApiRegistryListResponse(BaseModel):
    """分页的API列表响应"""

    items: list[ApiRegistryResponse]
    total: int
    page: int
    page_size: int


# ── RAG Search ──
class RagSearchRequest(BaseModel):
    """RAG检索请求（BM25 + 向量混合检索）"""

    query: str = Field(..., min_length=1, description="自然语言查询")
    top_k: int = Field(3, ge=1, le=50, description="返回结果数量")


class RagSearchResult(BaseModel):
    """RAG检索单条结果"""

    api_id: str
    api_name: str
    category: str | None
    score: float
    text: str


class RagSearchResponse(BaseModel):
    """RAG检索响应"""

    query: str
    results: list[RagSearchResult]
