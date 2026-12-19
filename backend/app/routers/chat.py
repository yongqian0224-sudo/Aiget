"""对话页：用户说生意 → 生成画像卡 → 确认 → 授权抖音 → 开始找人。"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth import current_user
from ..db import get_db
from ..enqueue import enqueue
from ..messages import post, to_dict
from ..models import Lead, Message, Persona, PlatformAccount, User
from ..services import stats
from .data import lead_dict
from ..services.persona import build_persona

router = APIRouter(prefix="/api", tags=["对话"])

WELCOME = "你好，我是你的销售助理。告诉我两件事就能开始：\n1. 你做哪块业务？\n2. 想找什么样的客户？\n例如：「我在杭州做代理记账，想找刚注册公司还没找会计的老板」"
PROGRESS_WORDS = ["进度", "怎么样", "现在", "情况", "有没有", "回复了吗"]


class TextIn(BaseModel):
    text: str


class PersonaIn(BaseModel):
    customer_type: str | None = None
    regions: list[str] | None = None
    modules: list[str] | None = None
    exclude: str | None = None
    keywords: list[str] | None = None


def persona_dict(p: Persona) -> dict:
    return {"id": p.id, "business": p.business, "customer_type": p.customer_type, "regions": p.regions,
            "modules": p.modules, "exclude": p.exclude, "keywords": p.keywords, "confirmed": p.confirmed}


@router.get("/messages")
def list_messages(after: int = 0, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not db.query(Message).filter_by(user_id=user.id).first():
        post(db, user.id, WELCOME)
    ms = db.query(Message).filter(Message.user_id == user.id, Message.id > after).order_by(Message.id).limit(300).all()
    out = []
    for m in ms:
        d = to_dict(m)
        if m.kind == "lead_card" and m.payload.get("lead_id"):
            lead = db.get(Lead, m.payload["lead_id"])
            if lead:
                d["lead"] = lead_dict(lead)
        out.append(d)
    return out


@router.post("/messages")
def send_message(body: TextIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    text = body.text.strip()[:1000]
    if not text:
        raise HTTPException(400, "内容为空")
    post(db, user.id, text, role="user")
    has_persona = db.query(Persona).filter_by(user_id=user.id, confirmed=True, active=True).first()
    if has_persona and any(w in text for w in PROGRESS_WORDS):
        post(db, user.id, stats.progress_text(stats.summary(db, user.id)), kind="progress")
        return {"ok": True}
    # 其余都当作描述/修改生意 → 生成新画像
    base = has_persona.raw_text + "\n补充：" if has_persona else ""
    data = build_persona(base + text)
    if data["missing"] and not data["keywords"]:
        post(db, user.id, data["missing"])
        return {"ok": True}
    p = Persona(user_id=user.id, raw_text=base + text, **{k: v for k, v in data.items() if k != "missing"})
    db.add(p)
    db.commit()
    post(db, user.id, "我整理了一份客户画像，你看看对不对，可以直接改：", kind="persona_card",
         payload={"persona": persona_dict(p)})
    if data["missing"]:
        post(db, user.id, data["missing"])
    return {"ok": True}


@router.put("/personas/{pid}")
def edit_persona(pid: int, body: PersonaIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(Persona, pid)
    if not p or p.user_id != user.id:
        raise HTTPException(404, "画像不存在")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(p, k, v)
    db.commit()
    return persona_dict(p)


@router.post("/personas/{pid}/confirm")
def confirm_persona(pid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(Persona, pid)
    if not p or p.user_id != user.id:
        raise HTTPException(404, "画像不存在")
    db.query(Persona).filter(Persona.user_id == user.id, Persona.id != pid).update({"active": False})
    p.confirmed, p.active = True, True
    db.commit()
    acc = db.query(PlatformAccount).filter_by(user_id=user.id, platform="douyin").first()
    if acc and acc.status == "active":
        post(db, user.id, f"好，按新画像开始找：{'、'.join(p.keywords[:6])}。找到合适的人我马上发你。")
        enqueue("run_cycle", user.id)
    else:
        post(db, user.id, "画像确认了。现在需要授权你的抖音号：我会用它在云端读同行视频的评论区、给意向客户发私信。",
             kind="auth_card")
    return persona_dict(p)
