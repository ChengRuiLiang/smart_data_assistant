from datetime import datetime

from sqlalchemy import DateTime, Enum, Index, Integer, String, Text, func
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.infra.database import Base


class ApiRegistry(Base):
    """API注册表：存储所有可用外部API的元信息，用于路由匹配和调用。"""

    __tablename__ = "api_registry"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)  # API显示名称
    description: Mapped[str] = mapped_column(Text, nullable=False)  # API功能的自然语言描述，用于RAG检索
    category: Mapped[str | None] = mapped_column(String(64), nullable=True)  # 分类：sales/inventory/customer/finance
    endpoint: Mapped[str] = mapped_column(String(255), nullable=False)  # 外部API请求地址
    input_schema: Mapped[dict] = mapped_column(JSON, nullable=False)  # 输入参数JSON Schema
    output_schema: Mapped[dict] = mapped_column(JSON, nullable=False)  # 输出字段JSON Schema
    example_questions: Mapped[list] = mapped_column(JSON, nullable=False)  # 示例用户问题，用于RAG检索匹配
    tags: Mapped[list | None] = mapped_column(JSON, nullable=True)  # 辅助匹配的标签/关键词
    status: Mapped[str] = mapped_column(
        Enum("active", "disabled", name="api_status"), default="active"
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)  # 乐观锁版本号
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (Index("idx_category", "category", "status"),)
