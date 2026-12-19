"""数据库表。第一次启动时自动建表（见 main.py）。"""
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def now():
    return datetime.utcnow()


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    phone: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    credits: Mapped[int] = mapped_column(Integer, default=50)  # 剩余留资点数
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class UserSettings(Base):
    __tablename__ = "user_settings"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    auto_reach: Mapped[bool] = mapped_column(Boolean, default=True)   # 自动触达，默认开启
    reach_delay_min: Mapped[int] = mapped_column(Integer, default=10)  # 潜客卡推送后多少分钟自动私信
    daily_dm_limit: Mapped[int] = mapped_column(Integer, default=30)
    min_interval_s: Mapped[int] = mapped_column(Integer, default=180)
    max_interval_s: Mapped[int] = mapped_column(Integer, default=720)
    paused_reason: Mapped[str | None] = mapped_column(String(200), nullable=True)


class Persona(Base):
    """客户画像。confirmed=True 后才会开始采集。"""
    __tablename__ = "personas"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    raw_text: Mapped[str] = mapped_column(Text)
    business: Mapped[str] = mapped_column(String(200), default="")
    customer_type: Mapped[str] = mapped_column(String(300), default="")
    regions: Mapped[list] = mapped_column(JSON, default=list)       # ["杭州"]
    modules: Mapped[list] = mapped_column(JSON, default=list)       # ["公司注册", "代理记账报税"]
    exclude: Mapped[str] = mapped_column(String(300), default="")
    keywords: Mapped[list] = mapped_column(JSON, default=list)      # 抖音搜索词
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class PlatformAccount(Base):
    """用户授权的抖音号。status: none / starting / need_code / need_qr / active / expired / failed"""
    __tablename__ = "platform_accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    platform: Mapped[str] = mapped_column(String(20), default="douyin")
    phone: Mapped[str] = mapped_column(String(20), default="")
    nickname: Mapped[str] = mapped_column(String(100), default="")
    status: Mapped[str] = mapped_column(String(20), default="none")
    qr_image: Mapped[str | None] = mapped_column(Text, nullable=True)  # 人脸验证二维码，base64 PNG
    note: Mapped[str] = mapped_column(String(300), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)
    __table_args__ = (UniqueConstraint("user_id", "platform"),)


class Lead(Base):
    """线索。status: raw(待核验) / rejected(未通过) / qualified(高意向) / not_fit(用户标记不合适)
    / sent(已私信) / replied(已回复) / contact(已留资)"""
    __tablename__ = "leads"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    persona_id: Mapped[int] = mapped_column(ForeignKey("personas.id"))
    platform: Mapped[str] = mapped_column(String(20), default="douyin")
    author_uid: Mapped[str] = mapped_column(String(120))       # 抖音 sec_uid
    author_name: Mapped[str] = mapped_column(String(120), default="")
    quote: Mapped[str] = mapped_column(Text)                   # 本人原话
    comment_id: Mapped[str] = mapped_column(String(64), default="")
    comment_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ip_location: Mapped[str] = mapped_column(String(50), default="")
    source_title: Mapped[str] = mapped_column(String(300), default="")
    source_url: Mapped[str] = mapped_column(String(300), default="")
    status: Mapped[str] = mapped_column(String(20), default="raw", index=True)
    score: Mapped[int] = mapped_column(Integer, default=0)
    module: Mapped[str] = mapped_column(String(50), default="")
    city: Mapped[str] = mapped_column(String(50), default="")
    reason: Mapped[str] = mapped_column(String(300), default="")
    contact: Mapped[str] = mapped_column(String(100), default="")
    qualified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    dm_attempts: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    __table_args__ = (UniqueConstraint("user_id", "platform", "comment_id"),)


class Message(Base):
    """对话页里的每一条消息。kind: text / persona_card / auth_card / lead_card / price_ask / progress / notice"""
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[str] = mapped_column(String(20), default="assistant")
    kind: Mapped[str] = mapped_column(String(20), default="text")
    text: Mapped[str] = mapped_column(Text, default="")
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class DMLog(Base):
    """私信记录。direction: out(我方发出) / in(客户回复)"""
    __tablename__ = "dm_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"), index=True)
    direction: Mapped[str] = mapped_column(String(5), default="out")
    text: Mapped[str] = mapped_column(Text, default="")
    ok: Mapped[bool] = mapped_column(Boolean, default=True)
    error: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class PriceItem(Base):
    """报价库：老板给出的口径，AI 只用这里的内容回答价格问题。"""
    __tablename__ = "price_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    question: Mapped[str] = mapped_column(String(300))
    answer: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Job(Base):
    """后台任务记录，用于看板和健康监控。kind: collect / screen / reach / replies / login"""
    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    ok: Mapped[bool] = mapped_column(Boolean, default=True)
    detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)
