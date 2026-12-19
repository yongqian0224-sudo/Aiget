import logging

from fastapi import FastAPI

from .db import Base, engine
from .routers import auth, chat, data, douyin

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="获客助手 API")
Base.metadata.create_all(engine)  # 第一版直接建表；以后表结构有变化再引入 Alembic 迁移

app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(douyin.router)
app.include_router(data.router)


@app.get("/api/health")
def health():
    return {"ok": True}
