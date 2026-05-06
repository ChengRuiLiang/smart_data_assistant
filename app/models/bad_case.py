from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.dialects.mysql import DECIMAL
from sqlalchemy.orm import Mapped, mapped_column

from app.infra.database import Base


class BadCase(Base):
    """坏案例记录：记录路由失败或回答错误的案例，用于持续优化检索与路由。"""

    __tablename__ = "bad_cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    conversation_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("conversations.id"), nullable=True  # 可能无关联会话
    )
    user_query: Mapped[str] = mapped_column(Text, nullable=False)  # 触发失败的原始用户问题
    route_layer: Mapped[str | None] = mapped_column(String(10), nullable=True)  # 失败发生的路由层：rule/rag/llm
    matched_api: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("api_registry.id"), nullable=True  # 匹配到的API（可能为空即未匹配）
    )
    rag_score: Mapped[float | None] = mapped_column(DECIMAL(5, 4), nullable=True)  # RAG检索得分
    failure_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)  # 失败原因描述
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)  # 是否已修复
    resolved_action: Mapped[str | None] = mapped_column(String(255), nullable=True)  # 采取的修复措施
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    __table_args__ = (
        Index("idx_resolved", "resolved", "created_at"),  # 按已修复状态+时间筛选
        Index("idx_api", "matched_api", "failure_reason"),  # 按API+失败原因聚合分析
    )
