from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Index, String, Text, func
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infra.database import Base


class Message(Base):
    """消息模型：存储会话中的单条消息，支持文本、结构化数据和元数据。"""

    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    conversation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("conversations.id"), nullable=False
    )
    role: Mapped[str] = mapped_column(
        Enum("user", "assistant", "system", "tool", name="message_role"),
        nullable=False,
    )
    content: Mapped[str | None] = mapped_column(Text, nullable=True)  # 消息文本内容
    structured_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # 结构化数据（表格/图表等）
    metadata_: Mapped[dict | None] = mapped_column("metadata", JSON, nullable=True)  # 附加元数据；字段名与Python保留字冲突，列名用"metadata"
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")  # noqa: F821

    __table_args__ = (Index("idx_conv_time", "conversation_id", "created_at"),)  # 按会话+时间排序查询
