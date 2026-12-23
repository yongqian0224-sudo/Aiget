import logging

from fastapi import FastAPI

from . import wx_models  # noqa: F401  注册 wx_messages 表，让下面的 create_all 建出来
from .db import Base, engine
from .routers import auth, chat, data, douyin, wechat

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="获客助手 API")
Base.metadata.create_all(engine)  # 第一版直接建表；以后表结构有变化再引入 Alembic 迁移

app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(douyin.router)
app.include_router(data.router)
app.include_router(wechat.router)


@app.get("/api/health")
def health():
    return {"ok": True}
