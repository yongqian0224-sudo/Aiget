"""微信助手 App 上报的消息记录。direction: in(客户发来) / out(AI 回复已发出)"""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def now():
    return datetime.utcnow()


class WxMessage(Base):
    __tablename__ = "wx_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    chat: Mapped[str] = mapped_column(String(120), index=True)   # 会话名（通知标题）
    sender: Mapped[str] = mapped_column(String(120), default="")
    direction: Mapped[str] = mapped_column(String(5), default="in")
    text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)
