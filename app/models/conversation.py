from datetime import datetime

from sqlalchemy import DateTime, Enum, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infra.database import Base


class Conversation(Base):
    """会话模型：管理用户与系统之间的多轮对话。"""

    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False)  # 关联的用户标识
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)  # 会话标题，可由首轮对话生成
    status: Mapped[str] = mapped_column(
        Enum("active", "archived", name="conversation_status"),
        default="active",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    messages: Mapped[list["Message"]] = relationship(back_populates="conversation")  # noqa: F821  # 会话下的所有消息

    __table_args__ = (
        Index("idx_user_status", "user_id", "status"),  # 按用户+状态查询
        Index("idx_updated", "updated_at"),  # 按更新时间排序
    )
