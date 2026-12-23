"""微信助手 App 的接口：App 读到微信新消息 → 上报 → AI 生成回复 → App 自动发出 → 上报已发送。
App 用和网页同一个手机号验证码登录，请求头带 Authorization: Bearer <token>。"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth import current_user
from ..db import get_db
from ..messages import post
from ..models import Persona, PriceItem, User
from ..services import wx_reply
from ..wx_models import WxMessage

router = APIRouter(prefix="/api/wx", tags=["微信助手"])


class InboundIn(BaseModel):
    chat: str
    sender: str = ""
    text: str
    is_group: bool = False
    want_reply: bool = True


class SentIn(BaseModel):
    chat: str
    text: str
    ok: bool = True
    error: str = ""


@router.post("/inbound")
def inbound(body: InboundIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    chat, text = body.chat.strip()[:120], body.text.strip()[:2000]
    if not chat or not text:
        raise HTTPException(400, "会话名或内容为空")
    db.add(WxMessage(user_id=user.id, chat=chat, sender=body.sender.strip()[:120], direction="in", text=text))
    db.commit()
    if not body.want_reply:
        return {"reply": ""}

    persona = (db.query(Persona).filter_by(user_id=user.id, confirmed=True, active=True).first()
               or db.query(Persona).filter_by(user_id=user.id).order_by(Persona.id.desc()).first())
    prices = db.query(PriceItem).filter_by(user_id=user.id).all()
    rows = (db.query(WxMessage).filter_by(user_id=user.id, chat=chat)
            .order_by(WxMessage.id.desc()).limit(12).all())
    history = [{"direction": m.direction, "text": m.text} for m in reversed(rows)]

    r = wx_reply.answer(persona.business if persona else "", history, prices)
    if r["need_owner"]:
        post(db, user.id, f"微信「{chat}」发来：{text[:200]}\n{r['question']}", kind="notice")
    return {"reply": r["text"]}


@router.post("/sent")
def sent(body: SentIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    chat = body.chat.strip()[:120]
    if body.ok:
        db.add(WxMessage(user_id=user.id, chat=chat, direction="out", text=body.text.strip()[:2000]))
        db.commit()
    else:
        post(db, user.id, f"给微信「{chat}」的自动回复没发出去：{body.error[:200]}\n回复内容：{body.text[:200]}",
             kind="notice")
    return {"ok": True}


@router.get("/messages")
def messages(chat: str = "", limit: int = 50, user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = db.query(WxMessage).filter_by(user_id=user.id)
    if chat:
        q = q.filter_by(chat=chat)
    rows = q.order_by(WxMessage.id.desc()).limit(min(max(limit, 1), 200)).all()
    return [{"id": m.id, "chat": m.chat, "sender": m.sender, "direction": m.direction, "text": m.text,
             "created_at": m.created_at.isoformat() + "Z"} for m in reversed(rows)]
